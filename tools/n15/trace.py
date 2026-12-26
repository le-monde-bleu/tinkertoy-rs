"""Observe both ARM binaries using the exact ELF and UART archive."""

from pathlib import Path as P
import sys, json, gzip, shutil, hashlib, time

sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs
from boot import board, sha

assert __debug__
root = P("results/open-assembly/n15")
inputs = {}
for name in ["twins", "trial"]:
    deps = P("target") / (name + "-arm/cache/thumbv7m-none-eabi/release/deps")
    for f in deps.glob("node-*"):
        if not f.suffix:
            inputs[sha(f)] = f
for key, default in json.loads((root / "defaults.json").read_bytes()).items():
    if not key.startswith("arm/"):
        continue
    role = key.split("/")[1]
    for side in ("control-" + role, role + "-" + default["case"]):
        record = json.loads((root / "arm" / (side + ".json")).read_bytes())
        d = P("target") / ("trace15-" + side)
        d.mkdir(exist_ok=True)
        out = root / "activity"
        out.mkdir(exist_ok=True)
        if "--resume" in sys.argv and (out / (side + ".json")).exists():
            continue
        if record["sha256"] not in inputs and "--partial" in sys.argv:
            continue
        print(side, flush=True)
        monitor = role if role in ("gateway", "lifecycle") else "monitor"
        image = d / (monitor + ".elf")
        shutil.copyfile(inputs[record["sha256"]], image)
        meta = obs.at.describe("rust", monitor, d.name)
        meta["role"] = role
        probe = obs.at.Trace(d, meta)
        if role not in ("gateway", "lifecycle"):
            probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.3 if role == "gateway" else 0.02
        with board.device(d.name, monitor, probe=probe) as sock:
            sock.settimeout(30)
            frames = record["frames"]
            if role == "lifecycle":
                board.receive(sock, frames.encode())
            else:
                if role in ("edge", "sampler"):
                    board.receive(sock, board.message(0, board.stack(image, "arm")))
                for frame in frames:
                    tx, rx = (frame["tx"], frame["rx"]) if role == "edge" else frame
                    if tx:
                        data = bytes.fromhex(tx)
                        if role == "thermal" and "--paced-thermal" in sys.argv:
                            # Keep wire bytes and order, space the 8-byte records.
                            for i in range(0, len(data), 8):
                                time.sleep(0.01)
                                sock.sendall(data[i : i + 8])
                        else:
                            sock.sendall(data)
                    board.receive(sock, bytes.fromhex(rx))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        active = obs.ar.replay(meta, raw)
        print(active["joint"], flush=True)
        (out / (side + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
        (out / (side + ".json")).write_text(
            json.dumps(dict(active=active, meta=meta), indent=2) + "\n", newline="\n"
        )
