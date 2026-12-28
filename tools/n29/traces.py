"""Replay each dedicated ARM binary with the execution plugin."""

from pathlib import Path as P
import sys, json, gzip

sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs
from boot import board, sha

assert __debug__
base = P("results/open-assembly/n29")
out = base / "trial-traces"
out.mkdir(exist_ok=True)
for group, n in [("factors", 14), ("rollback", 5), ("relations", 7), ("layout", 4)]:
    rows = json.loads((base / group / "arm.json").read_bytes())
    assert len(rows) == n
    for name, row in rows.items():
        key = group + "-" + name
        d = P("target") / ("t29-" + key)
        d.mkdir(exist_ok=True)
        image = d / "monitor.elf"
        image.write_bytes(
            gzip.decompress((base / group / ("arm-" + name + ".elf.gz")).read_bytes())
        )
        assert sha(image) == row["sha"]
        meta = obs.at.describe("rust", "monitor", d.name)
        meta["role"] = "mixed" if "pairs" in row else "pipeline"
        probe = obs.at.Trace(d, meta)
        probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.02
        with board.device(d.name, "monitor", probe=probe) as sock:
            sock.settimeout(35)
            if "pairs" in row:
                board.receive(sock, b"N27!")
            for tx, rx in row.get("pairs", row.get("frames")):
                if tx:
                    sock.sendall(bytes.fromhex(tx))
                board.receive(sock, bytes.fromhex(rx))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        active = obs.ar.replay(meta, raw)
        print(key, active["kernel"], active["user"], active["joint"], flush=True)
        (out / (key + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
        (out / (key + ".json")).write_text(
            json.dumps(dict(active=active, meta=meta), indent=2) + "\n", newline="\n"
        )
