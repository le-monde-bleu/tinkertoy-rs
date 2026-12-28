"""Re-observe UART scheduling variation, preserving the first recorded run."""

from pathlib import Path as P
import gzip, sys, json

sys.path.insert(0, "tools/n12")
import observe as obs
from boot import sha, board

assert __debug__
root = P("results/open-assembly")
dest = root / "n24/repeat"
dest.mkdir(exist_ok=True)
work = P("target/thermal24")
work.mkdir(exist_ok=True)
for n in range(6):
    for v in (22, 24):
        meta_src = root / f"n{v}"
        rec = json.loads((meta_src / "defaults-arm/thermal-0.json").read_bytes())
        d = work / "monitor.elf"
        d.write_bytes(
            gzip.decompress((meta_src / f"ir/{v}-arm-thermal.elf.gz").read_bytes())
        )
        assert sha(d) == rec["sha256"]
        meta = obs.at.describe("rust", "monitor", work.name)
        meta["role"] = "thermal"
        probe = obs.at.Trace(work, meta)
        probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.02
        with board.device(work.name, "monitor", probe=probe) as s:
            s.settimeout(30)
            for tx, rx in rec["frames"]:
                if tx:
                    s.sendall(bytes.fromhex(tx))
                board.receive(s, bytes.fromhex(rx))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        active = obs.ar.replay(meta, raw)
        key = f"{v}-{n}"
        (dest / (key + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
        (dest / (key + ".json")).write_text(
            json.dumps(dict(active=active, meta=meta), indent=1) + "\n", newline="\n"
        )
        print(key, active["kernel"], active["user"], active["joint"], flush=True)
