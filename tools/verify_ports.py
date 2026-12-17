"""Validate the archived observations without depending on a new compiler build."""

import csv, hashlib, json, statistics, sys, math
from pathlib import Path

root = Path("results/2026-12-18-ports")


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


for name, h in json.loads((root / "hashes.json").read_text()).items():
    assert digest(root / name) == h, name
summary = json.loads((root / "summary.json").read_text())
logs = (root / "run.log").read_text()
assert "TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS" in logs
assert "Lifecycle rollback, preemption, block, wake and stack reuse x6 PASS" in logs
assert logs.count("three-board controller PASS") == 3


def samples(file):
    with (root / file).open() as f:
        rows = list(csv.DictReader(f))
    assert [int(r["sample"]) for r in rows] == list(range(1, 1001))
    return rows


rows = samples("rtt.csv")
for system, group in summary.items():
    values = [float(r[system]) for r in rows]
    assert all(math.isfinite(t) and t > 0 for t in values)
    assert statistics.median(values) == group["median_ms"]
    assert f"{system} gateway 1000 " in logs
    assert f"{system} 50/51/30/29 PASS" in logs
    assert f"{system} malformed, fragmented, binary and burst PASS" in logs
    for name in ["monitor", "actuator", "gateway"]:
        m = group[name]
        assert 0 < m["file_bytes"] <= m["loaded_bytes"]
        if system != "ia32":
            assert (
                sum(m["stack_symbols"].values()) + m["ram_excluding_stacks"]
                == m["ram_span"]
            )
        if "--images" in sys.argv:
            from ports import layout

            assert layout(Path("target", system, name + ".elf"), system) == m, (
                system,
                name,
            )
    print(system, group["median_ms"], "ms PASS")
old = samples("freertos-polling.csv")
assert statistics.median(float(r["ms"]) for r in old) == 129.07995
print(
    "PASS: 9 application records, 3 controller runs, 3000 primary and 1000 exploratory samples"
)
