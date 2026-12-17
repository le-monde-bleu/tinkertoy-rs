"""Supplement to paper Table VI. Count inspectable file groups, not developer effort."""

import csv
from pathlib import Path

groups = {
    "Rust board + services + applications": [
        "examples/board/mod.rs",
        "examples/board/switch.s",
    ],
    "Rust protocol and application helpers": ["src/wire.rs"],
    "Rust Monitor entry": ["examples/sensor.rs"],
    "Rust Actuator entry": ["examples/actuator.rs"],
    "Rust Gateway entry": ["examples/gateway.rs"],
}
for name in ("Moisture", "Actuator", "Gateway"):
    base = Path("target/ref/Kernel-" + name + "/Sources")
    files = sorted(p.as_posix() for p in base.iterdir() if p.suffix in (".cpp", ".hpp"))
    if not files:
        raise RuntimeError(base)
    groups["C++ " + name + " top-level Sources"] = files


def count(path):
    # Scope has line comments and a few C-style block comments.
    # Inline comments on a code line do not change its count.
    total = 0
    block = False
    for line in Path(path).read_text(encoding="utf8").splitlines():
        line = line.strip()
        if block:
            if "*/" not in line:
                continue
            block = False
            line = line.split("*/", 1)[1].strip()
        if line.startswith("/*"):
            block = "*/" not in line
            continue
        if line and not line.startswith("//"):
            total += 1
    return total


out = Path("target/results")
out.mkdir(parents=True, exist_ok=True)
with (out / "lines.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(["scope", "file", "nonblank_noncomment_lines"])
    for name, files in groups.items():
        sizes = [count(file) for file in files]
        for file, size in zip(files, sizes):
            w.writerow([name, file, size])
        print(name, sum(sizes))
