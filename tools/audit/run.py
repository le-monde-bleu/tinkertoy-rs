"""Reproduce the ARM source audit from the repository root. Use --host to run probes."""

import argparse, csv, hashlib, io, os, re, subprocess
from collections import Counter
from pathlib import Path

import sys

sys.path.insert(0, "tools")
from workspace import library

OUT = Path("results/architecture-p2/audit")
TOOLS = Path("tools/audit")
seen = {}
rows = []
parts = []
totals = Counter()
# Inclusive ranges in pinned sources. Selected buckets never overlap.
BANDS = {
    "FIFO.hpp": ("policy_variants", [(68, 109), (124, 156), (163, 204)]),
    "PrioritizedSingleQueue.hpp": (
        "policy_variants",
        [(70, 112), (127, 160), (167, 209)],
    ),
    "PrioritizedMultiQueue.hpp": (
        "policy_variants",
        [
            (41, 120),
            (134, 202),
            (270, 316),
            (340, 419),
            (433, 501),
            (513, 561),
            (570, 616),
        ],
    ),
    "Print.c": (
        "disabled_print",
        [
            (114, 116),
            (303, 325),
            (328, 571),
            (723, 726),
            (740, 742),
            (755, 773),
            (823, 829),
            (831, 833),
        ],
    ),
    "BinaryBuddyAllocator.hpp": ("debug_buddy", [(44, 46), (499, 539), (803, 819)]),
}
WHOLE = {
    "policy_factory": "PolicyMaker.hpp",
    "cpp_runtime": "C++Support.cpp crti.c crtn.c",
    "type_helpers": "Types.hpp Comparable.hpp Equatable.hpp Hashable.hpp Incrementable.hpp Decrementable.hpp",
    "bits_bytes": "BitMasks.hpp BitOptions.hpp ByteSwapper.hpp SignificantBit.hpp",
    "containers": "LinkedList.hpp Listable.hpp StaticBitVector.hpp ClosedRange.hpp",
    "diagnostics": "Debug.hpp BytesPrinter.hpp",
    "memory_helpers": "Memory.c Memory.h",
}


def module(group, f):
    if group == "core":
        if f.suffix != ".rs":
            return f.parts[2]
        if f.stem in ("kernel", "scheduler", "assembly"):
            return "Scheduler"
        if f.stem in ("memory", "heap", "overlay", "bitmap"):
            return "MemoryAllocator"
        if f.stem == "lib":
            return "ModuleIndex"
        return "Execution"
    if group == "support":
        return "Print" if f.stem.lower() == "print" else "OtherLibrary"
    return group


def add(lang, group, file, ranges=None):
    file = Path(file)
    raw = file.read_text(encoding="utf-8-sig")
    code = re.sub(
        r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*',
        lambda m: m[0] if m[0].startswith('"') else "\n" * m[0].count("\n"),
        raw,
        flags=re.S,
    ).splitlines()
    lines = {
        i: s.strip()
        for i, s in enumerate(code, 1)
        if s.strip() and (not ranges or any(a <= i <= b for a, b in ranges))
    }

    key = lang, tuple(lines.values())
    duplicate = seen.get(key, "")
    if lines:
        seen.setdefault(key, file.as_posix())
    m = module(group, file)
    unique = 0 if duplicate else len(lines)
    totals[m, lang] += len(lines)
    totals[m, lang + "-unique"] += unique
    rows.append(
        [
            lang,
            m,
            file.as_posix(),
            ";".join(f"{a}-{b}" for a, b in ranges) if ranges else "all",
            len(lines),
            unique,
            duplicate,
            hashlib.sha256(raw.encode()).hexdigest(),
        ]
    )
    if lang != "C++" or duplicate or group == "linker":
        return
    buckets = {
        name: [(1, len(raw.splitlines()))]
        for name, files in WHOLE.items()
        if file.name in files.split()
    }
    if file.name in BANDS:
        tag, spans = BANDS[file.name]
        buckets[tag] = spans
    if file.name == "Print.c":
        buckets["buffer_wrappers"] = [(871, 890), (898, 902)]
        buckets["callback_wrapper"] = [(904, len(raw.splitlines()))]
    # Count only non-overlapping physical lines. Include directives are not
    # comparable one-for-one to Rust imports, so do not infer a language effect.
    assigned = set()
    for tag, spans in buckets.items():
        for a, b in spans:
            ids = {i for i in lines if a <= i <= b}
            if assigned & ids or not ids:
                raise ValueError(file)
            assigned.update(ids)
            parts.append([tag, file.as_posix(), a, b, len(ids)])

    for i, line in lines.items():
        if i in assigned:
            continue
        if line.startswith("#include"):
            tag = "includes"
        elif re.match(r"^(pinfo|pmesg|perr|pwarning)\(", line):
            tag = "log_starts"
        else:
            continue
        parts.append([tag, file.as_posix(), i, i, 1])


def cpp(group, root):
    for f in sorted(Path("target/ref", root).rglob("*")):
        if (
            f.suffix in [".cpp", ".hpp", ".c", ".h", ".s", ".S"]
            and "CMSIS" not in f.parts
            and f.name
            not in [
                "doctest.h",
                "TestSuite.hpp",
                "Experiments.hpp",
                "User.cpp",
                "User.hpp",
                "CoAP.hpp",
            ]
        ):
            add("C++", group, f)


for folder in ["Scheduler", "Execution", "MemoryAllocator"]:
    cpp("core", folder + "/Sources")
cpp("support", "TinkerLibrary/TinkerLibrary")
for folder in [
    "Architecture/ARM",
    "Runtime/ARM",
    "Kernel-Moisture/Sources",
    "Kernel-Actuator/Sources",
    "Kernel-Gateway/Sources",
]:
    cpp("board", folder)
for f in sorted(
    p
    for root in ["src", "components", "foundation", "interfaces"]
    for p in Path(root).rglob("*.rs")
):
    if f.name == "monitor.rs":
        continue
    if f.name == "task.rs":
        add("Rust", "core", f, [(1, 101), (135, len(f.read_text().splitlines()))])
    elif f.name == "wire.rs":
        add("Rust", "board", f, [(4, 20), (35, 42)])
    elif f.name == "lib.rs" and f.parent == Path("src"):
        add("Rust", "core", f, [(1, len(f.read_text().splitlines()) - 1)])
    else:
        add("Rust", "support" if f.name == "print.rs" else "core", f)
for role in ["sensor", "actuator", "gateway"]:
    f = Path("examples", role + ".rs")
    add("Rust", "board", f, [(1, 1), (6, len(f.read_text().splitlines()))])
f = Path("examples/board/mod.rs")
board_lines = f.read_text().splitlines()
reader = board_lines.index('extern "C" fn reader() {') + 1
halt = board_lines.index("fn halt() -> ! {") + 1
add("Rust", "board", f, [(1, reader - 1), (halt, len(board_lines))])
for path in [
    "platforms/bounds.rs",
    "platforms/irq.rs",
    "platforms/io.rs",
    "platforms/cortex_m3/mod.rs",
    "platforms/cortex_m3/mask.rs",
    "platforms/cortex_m3/switch.s",
    "boards/lm3s811/mod.rs",
    "platforms/arena.rs",
]:
    add("Rust", "board", path)

for role in ("Moisture", "Actuator", "Gateway"):
    add("C++", "linker", f"target/ref/Kernel-{role}/Kernel.ld")
add("Rust", "linker", "boards/lm3s811/link.ld")


def probes():
    out = Path("target/audit")
    out.mkdir(parents=True, exist_ok=True)
    ext = ".exe" if os.name == "nt" else ""

    def run(args):
        return subprocess.check_output(args, text=True)

    def values(path):
        return dict(line.split("=") for line in run([path]).splitlines())

    cpp = {}
    for name in ("cases", "fast"):
        exe = out / (name + ext)
        run(
            [
                os.environ.get("CXX", "g++"),
                "-std=c++20",
                "-Itarget/ref/Scheduler/Sources",
                "-Itarget/ref/MemoryAllocator/Sources",
                "-Itarget/ref/TinkerLibrary/TinkerLibrary",
                TOOLS / (name + ".cpp"),
                "-o",
                exe,
            ]
        )
        cpp.update(values(exe))
    libdir = Path("target/ref/TinkerLibrary/TinkerLibrary")
    exe = out / ("buffer" + ext)
    run(
        [
            os.environ.get("CC", "gcc"),
            "-I",
            libdir,
            TOOLS / "buffer.c",
            libdir / "Print.c",
            "-o",
            exe,
        ]
    )
    cpp.update(values(exe))
    exe = out / ("rust_cases" + ext)
    run(
        [
            "rustc",
            "--edition=2021",
            TOOLS / "cases.rs",
            *library([]),
            "-o",
            exe,
        ]
    )
    rust = values(exe)
    if cpp.keys() != rust.keys() or len(rust) != 24:
        raise ValueError((cpp, rust))
    return [[k, cpp[k], rust[k], int(cpp[k] == rust[k])] for k in cpp]


def emit(name, head, records):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head.split())
    w.writerows(records)
    path = OUT / (name + ".csv")
    if args.write:
        path.write_text(buf.getvalue(), encoding="utf8", newline="\n")
    if path.read_text(encoding="utf8") != buf.getvalue():
        raise ValueError(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--host", action="store_true")
    args = parser.parse_args()
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
    emit(
        "files",
        "version module path ranges sloc unique_sloc duplicate_of sha256_utf8_lf",
        rows,
    )
    emit("bands", "reason path start end sloc", parts)
    data = []
    for m in (
        "Scheduler",
        "Execution",
        "MemoryAllocator",
        "ModuleIndex",
        "Print",
        "OtherLibrary",
        "board",
        "linker",
    ):
        data.append([m, totals[m, "C++"], totals[m, "C++-unique"], totals[m, "Rust"]])
    emit("modules", "module cpp cpp_unique rust", data)
    print(data)
    reasons = Counter()
    for tag, *_, n in parts:
        reasons[tag] += n
    # C++ source inventory, not estimates of the porting cost of a feature.
    body = [r for r in data if r[0] != "linker"]
    raw, unique, rust = [sum(r[i] for r in body) for i in (1, 2, 3)]
    reasons["duplicate_files"] = raw - unique
    reasons["unclassified"] = raw - sum(reasons.values())
    emit("inventory", "cpp_source_category sloc", sorted(reasons.items()))
    print(reasons)
    print("C++, C++ unique, Rust, delta", raw, unique, rust, raw - rust)
    if args.host:
        observed = probes()
        if any(not row[-1] for row in observed):
            raise ValueError(observed)
        emit("cases", "case cpp rust same", observed)
        print(observed)
