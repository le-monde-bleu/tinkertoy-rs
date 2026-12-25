"""Trace the same four ARM control ELFs through their last UART response."""

from boot import board, P, json, sha, shutil
import active_trace as at, active_report as ar, gzip
from measure import layout

out = P("results/open-assembly/n10")
records = {}
for k, v in json.loads((out / "matched.json").read_bytes()).items():
    if "-arm-" not in k:
        continue
    d = P("target/n10-trace")
    d.mkdir(exist_ok=True)
    p = d / "monitor.elf"
    shutil.copyfile(P("target/n10") / k / "monitor.elf", p)
    assert sha(p) == v["sha"]
    meta = at.describe("rust", p.stem, d.name)
    meta["role"] = "pipeline"  # use SVC as the required exception, not RX
    probe = at.Trace(d, meta)
    meta["icount"] = probe.icount = "shift=3,sleep=off"
    probe.startup_delay = 0.02
    with board.device(d.name, p.stem, probe=probe) as sock:
        sock.settimeout(20)
        expected = bytes.fromhex(v["trace"])
        assert board.receive(sock, expected) == expected
    raw = probe.path.read_bytes()
    meta.update(records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little"))
    stats = ar.replay(meta, raw)
    records[k] = dict(meta=meta, stats=stats, plugin=sha(at.DLL))
    (out / (k + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    print(k, stats["joint"])
(out / "active.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
