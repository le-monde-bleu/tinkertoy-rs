from pathlib import Path as P
import sys, json, gzip

sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs
from boot import board, sha

assert __debug__
out = P("results/open-assembly/n27/mixed")
for key in ("arm-plain", "arm-log"):
    row = json.loads((out / "records.json").read_bytes())[key]
    d = P("target") / ("measured27-" + key)
    d.mkdir(exist_ok=True)
    image = d / "monitor.elf"
    image.write_bytes(gzip.decompress((out / (key + ".elf.gz")).read_bytes()))
    assert sha(image) == row["sha"]
    meta = obs.at.describe("rust", "monitor", d.name)
    meta["role"] = "mixed"
    probe = obs.at.Trace(d, meta)
    probe.icount = meta["icount"] = "shift=3,sleep=off"
    probe.startup_delay = 0.02
    with board.device(d.name, "monitor", probe=probe) as sock:
        sock.settimeout(30)
        board.receive(sock, b"N27!")
        for tx, rx in row["pairs"]:
            sock.sendall(bytes.fromhex(tx))
            board.receive(sock, bytes.fromhex(rx))
    raw = probe.path.read_bytes()
    meta.update(records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little"))
    active = obs.ar.replay(meta, raw)
    print(key, active["kernel"], active["user"], active["joint"])
    (out / (key + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    (out / (key + ".json")).write_text(
        json.dumps(dict(active=active, meta=meta), indent=2) + "\n", newline="\n"
    )
