"""Recompute archived results independently of the disposable build cache."""

import csv
import hashlib
import sys
import json
import re
import statistics
import struct
from pathlib import Path

from measure import layout, report

root = Path("results") / (sys.argv[1] if len(sys.argv) > 1 else "2026-12-17")
if (root / "hashes.json").is_file():
    hashes = json.loads((root / "hashes.json").read_text())
    for file, digest in hashes.items():
        assert hashlib.sha256((root / file).read_bytes()).hexdigest() == digest, file
    if (root / "print.bin").is_file():
        lines = (root / "print.bin").read_bytes().splitlines(keepends=True)
        assert len(lines) == 8 and lines[::2] == lines[1::2]
        assert (
            "TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS"
            in (root / "parity.log").read_text()
        )
        with (root / "table-vi.csv").open() as stream:
            table = list(csv.DictReader(stream))
        assert len(table) == 24 and all(
            int(row["physical"]) - int(row["paper"]) == int(row["delta"])
            for row in table
        )
        print("PASS: ARM printf pairs, IA-32 trace, Table VI deltas")
    headers = 0
    for version, group in json.loads((root / "stack-exp.json").read_text()).items():
        for role, expected in group.items():
            file = root / f"{version}-{role}.elf"
            flash, ram, _, stacks = layout(file)
            snapshot = file.with_suffix(".ram").read_bytes()
            assert len(stacks) == (4 if role == "gateway" else 1)
            for start, end in stacks:
                # prev and next carry the reference allocator's FIRE/WOLF values.
                expected_header = struct.pack(
                    "<IIII", 0x46495245, 0x574F4C46, end - start, 0x55534544
                )
                assert snapshot[start - 16 : start] == expected_header, (file, start)
                headers += 1
            assert expected == dict(
                flash=flash,
                static_ram=ram,
                stack_offsets=[a for a, b in stacks],
                sha256=hashes[file.name],
            )
    assert headers == 12
    print("PASS: 12 allocated ARM stack headers")
    print("PASS:", len(hashes), "archived ELF and RAM hashes, stack experiment layouts")
summary = json.loads((root / "summary.json").read_text())
with (root / "rtt.csv").open() as f:
    rows = list(csv.DictReader(f))
assert [int(row["sample"]) for row in rows] == list(range(1, 1001))
for variant, group in summary.items():
    samples = [float(row[variant + "_ms"]) for row in rows]
    assert group["time_ms"] == dict(
        n=len(samples),
        min=min(samples),
        max=max(samples),
        median=statistics.median(samples),
        mean=statistics.mean(samples),
        sd=statistics.pstdev(samples),
    )
    for role, metrics in group.items():
        if role != "time_ms":
            assert report(root / f"{variant}-{role}.elf") == metrics, (variant, role)
for role, sizes in json.loads((root / "eval_flash_ram.json").read_text()).items():
    assert list(layout(root / f"eval-{role}.elf")[:2]) == sizes
for path in map(
    Path,
    [
        "README.md",
        "TRACKING.md",
        "docs/ARCHITECTURE.md",
        "docs/VALIDATION.md",
        "docs/PORTS.md",
        "docs/ACTIVE_STACK.md",
        "docs/KERNEL_AUDIT.md",
        "docs/COMPATIBILITY.md",
        "docs/ASSEMBLY.md",
        "docs/ROUND12.md",
        "docs/ACCEPTANCE.md",
        "docs/SAFETY.md",
        "docs/OPTIMIZATION.md",
        "docs/RUNTIME_CHECKS.md",
        "docs/CHECK_COST.md",
        "docs/SYSTICK.md",
    ],
):
    for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf8")):
        if not link.startswith("https://"):
            assert (path.parent / link).is_file(), (path, link)
print(
    "PASS: 10 ELF layouts, 7 digests and SRAM snapshots, 3000 samples, relative links"
)
