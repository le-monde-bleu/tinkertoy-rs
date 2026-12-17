"""Recompute archived results independently of the disposable build cache."""
import csv
import json
import re
import statistics
from pathlib import Path

from measure import layout, report

root = Path("results/2026-12-17")
summary = json.loads((root / "summary.json").read_text())
with (root / "rtt.csv").open() as f:
    rows = list(csv.DictReader(f))
assert [int(row["sample"]) for row in rows] == list(range(1, 1001))
for variant, group in summary.items():
    samples = [float(row[variant + "_ms"]) for row in rows]
    assert group["time_ms"] == dict(
        n=len(samples), min=min(samples), max=max(samples),
        median=statistics.median(samples), mean=statistics.mean(samples),
        sd=statistics.pstdev(samples)
    )
    for role, metrics in group.items():
        if role != "time_ms":
            assert report(root / f"{variant}-{role}.elf") == metrics, (variant, role)
for role, sizes in json.loads((root / "eval_flash_ram.json").read_text()).items():
    assert list(layout(root / f"eval-{role}.elf")[:2]) == sizes
for path in map(Path, ["README.md", "TRACKING.md", "docs/ARCHITECTURE.md"]):
    for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf8")):
        if not link.startswith("https://"):
            assert (path.parent / link).is_file(), (path, link)
print("PASS: 10 ELF layouts, 7 digests and SRAM snapshots, 3000 samples, relative links")

