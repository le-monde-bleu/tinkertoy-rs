"""Supplement to paper Table VI. Count inspectable file groups, not developer effort."""

import csv
from pathlib import Path

groups = {
    "Rust board + services + applications": [
        "systems/common/arm/mod.rs",
        "systems/common/arm/events.rs",
        "systems/gateway/workers.rs",
        "platforms/bounds.rs",
        "platforms/irq.rs",
        "platforms/io.rs",
        "platforms/cortex_m3/mod.rs",
        "platforms/cortex_m3/mask.rs",
        "platforms/cortex_m3/switch.s",
        "boards/lm3s811/mod.rs",
    ],
    "Rust formatted printing": ["components/services/src/print.rs"],
    "Rust protocol and application helpers": ["protocol/src/wire.rs"],
    "Rust application API": ["api/src/lib.rs"],
    "Rust application callbacks": [
        f"applications/{n}/src/lib.rs"
        for n in ("monitor", "actuator", "gateway", "lifecycle")
    ],
    "Rust application bindings": [
        f"bindings/{n}.rs" for n in ("monitor", "actuator", "gateway", "lifecycle")
    ],
    "Rust Monitor entry": ["systems/monitor/main.rs", "systems/monitor/arm.rs"],
    "Rust Actuator entry": ["systems/actuator/main.rs", "systems/actuator/arm.rs"],
    "Rust Gateway entry": ["systems/gateway/main.rs", "systems/gateway/arm.rs"],
}
for name in ("Moisture", "Actuator", "Gateway"):
    base = Path("target/ref/Kernel-" + name + "/Sources")
    files = sorted(p.as_posix() for p in base.iterdir() if p.suffix in (".cpp", ".hpp"))
    if not files:
        raise RuntimeError(base)
    groups["C++ " + name + " top-level Sources"] = files


def count(path, start=1, end=None):
    # Scope has line comments and a few C-style block comments.
    # Inline comments on a code line do not change its count.
    total = 0
    block = False
    for line in Path(path).read_text(encoding="utf8").splitlines()[start - 1 : end]:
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

# Physical ranges in the pinned Sources trees. Inclusive of signatures and braces.
components = [
    "Scheduler",
    "TCB",
    "Controller",
    "Mapper",
    "Dispatcher",
    "ISR",
    "Init Tasks",
    "Startup",
]
paper = [
    [8, 1, 1, 21, 2, 12, 7, 13],
    [8, 1, 1, 23, 2, 36, 7, 12],
    [8, 29, 14, 17, 1, 29, 13, 11],
]
ranges = [
    [
        (26, 41),
        (19, 28),
        (14, 14),
        (139, 183),
        (189, 195),
        (47, 92),
        (132, 144),
        (149, 189),
    ],
    [
        (26, 44),
        (19, 22),
        (14, 14),
        (172, 216),
        (222, 228),
        (53, 100),
        (122, 134),
        (139, 174),
    ],
    [
        (27, 46),
        (16, 73),
        (13, 47),
        (118, 151),
        (157, 157),
        (29, 80),
        (99, 138),
        (143, 170),
    ],
]
with (out / "table-vi.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(
        ["role", "component", "file", "first", "last", "paper", "physical", "delta"]
    )
    for i, name in enumerate(["Moisture", "Actuator", "Gateway"]):
        prefix = "Thread" if i == 2 else "Event"
        files = [
            prefix + x + ".hpp"
            for x in [
                "Scheduler",
                "ControlBlock",
                "Controller",
                "Dispatcher",
                "Dispatcher",
                "Dispatcher",
            ]
        ] + ["Main.cpp"] * 2
        total = 0
        for component, file, (a, b), expected in zip(
            components, files, ranges[i], paper[i], strict=True
        ):
            path = Path("target/ref/Kernel-" + name + "/Sources") / file
            actual = count(path, a, b)
            total += actual
            w.writerow(
                [name, component, file, a, b, expected, actual, actual - expected]
            )
        print("Table VI", name, sum(paper[i]), total)
