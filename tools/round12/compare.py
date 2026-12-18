"""Paired lifecycle, retained policies and deterministic buddy fragmentation."""

import os, random, sys, subprocess as sp, hashlib, json
from pathlib import Path

src = Path("tools/round12")
build = Path("target/round12")
build.mkdir(exist_ok=True)
out = Path("results/2026-12-18-round12")
suffix = ".exe" if os.name == "nt" else ""
cpp = build / ("cpp" + suffix)
rust = build / ("rs" + suffix)
flags = [
    os.getenv("CXX", "g++"),
    "-std=c++20",
    "-Itarget/ref/Scheduler/Sources",
    "-Itarget/ref/MemoryAllocator/Sources",
    "-Itarget/ref/TinkerLibrary/TinkerLibrary",
    "-Itarget/ref/Execution/Sources",
    src / "reference.cpp",
]
p = sp.run(flags + ["-DNORMAL", "-fsyntax-only"], capture_output=True)
assert p.returncode and b"typename Maker::destroy" in p.stderr, p.stderr[:1000]
sp.run(flags + ["-o", cpp], check=True)
lib = build / "libkernel.rlib"
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--crate-type=rlib",
        "--crate-name=tinkertoy_rs",
        "--cfg",
        'feature="alloc"',
        "src/lib.rs",
        "-o",
        lib,
    ],
    check=True,
)
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--extern",
        f"tinkertoy_rs={lib}",
        src / "probe.rs",
        "-o",
        rust,
    ],
    check=True,
)
ops = [(0, 64), (1, 16), (0, 0), (2, 16), (1, 0), (2, 0)]
rng = random.Random(12)
for epoch in range(32):
    used = set()
    for _ in range(32):
        i = rng.randrange(16)
        if i in used:
            used.remove(i)
            ops.append((i, 0))
        else:
            used.add(i)
            ops.append(
                (
                    i,
                    rng.choice(
                        [1, 8, 15, 16, 17, 24, 32, 33, 64, 65, 128, 129, 256, 257]
                    ),
                )
            )
    ops.extend((i, 0) for i in sorted(used))
    ops.extend([(0, 256), (0, 0)])
seq = "".join(f"{i} {n}\n" for i, n in ops)


def trace(exe):
    return sp.check_output([exe], input=seq, text=True, timeout=15).splitlines()


# Preserve the failure with the unmodified upstream allocator. Stop before
# attempting any free after the overlapping result.
minimal = "0 128\n1 128\n2 64\n"


def failure(exe):
    return sp.check_output([exe], input=minimal, text=True).splitlines()


original = failure(cpp)
safe = failure(rust)
assert (
    original[:-1] == safe[:-1]
    and original[-1] == "alloc,2,64,128"
    and safe[-1] == "alloc,2,64,-1"
)
header = Path(
    "target/ref/MemoryAllocator/Sources/MemoryAllocator/BinaryBuddyAllocator.hpp"
)
patched = build / "fixed/MemoryAllocator" / header.name
patched.parent.mkdir(parents=True, exist_ok=True)
text = header.read_text(encoding="utf8")
old = "range.lowerBound += this->isLeftChild(index) ? 2 : 1;"
new = "range.lowerBound = index + (this->isLeftChild(index) ? 2 : 1);\n                if (range.lowerBound > range.upperBound) {\n                    auto higher = this->getFreeBlockOfOrder(order + 1);\n                    return higher < 0 ? -1 : static_cast<ssize_t>(this->splitBlock(higher));\n                }"
assert text.count(old) == 1
patched.write_text(text.replace(old, new), encoding="utf8")
fixed = build / ("fixed_cpp" + suffix)
sp.run(
    [
        flags[0],
        "-I" + str(patched.parent.parent),
        "-I" + str(header.parent),
        *flags[1:],
        "-o",
        fixed,
    ],
    check=True,
)
assert failure(fixed) == safe
a, b = trace(fixed), trace(rust)
assert len(a) == len(b) == 9 + len(ops)
for i, (x, y) in enumerate(zip(a, b)):
    if x != y:
        raise ValueError((i, x, y, a[max(0, i - 8) : i]))
assert a[12] == "alloc,2,16,80"
assert a[-2] == "alloc,0,256,0"
# Independently check validity, alignment, non-overlap and lack of space.
live = {}
noops = 0
lines = ["step,id,request,cpp_fixed,rust"]
for step, ((slot, n), left, right) in enumerate(zip(ops, a[9:], b[9:])):
    if not n:
        if live.pop(slot, None) is None:
            noops += 1
        lines.append(f"{step},{slot},0,free,free")
        continue
    span = max(16, 1 << (n - 1).bit_length())
    off = int(left.split(",")[-1])
    lines.append(f"{step},{slot},{n},{off},{right.split(',')[-1]}")

    def available(start):
        return all(
            start + span <= base or base + length <= start
            for base, length in live.values()
        )

    if off < 0:
        assert not any(available(start) for start in range(0, 257 - span, span)), step
    else:
        assert (
            slot not in live
            and off % span == 0
            and off + span <= 256
            and available(off)
        ), step
        live[slot] = (off, span)
assert not live
log = out / "buddy.csv"
if "--write" in sys.argv:
    out.mkdir(exist_ok=True)
    log.write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")
assert log.read_text().splitlines() == lines
summary = dict(
    empty_releases=noops,
    original=original,
    corrected=safe,
    original_header=hashlib.sha256(text.encode()).hexdigest(),
    test_copy_change=[old, new],
    operations=len(ops),
    allocations=sum(n > 0 for _, n in ops),
    rejected=sum(s.endswith(",-1") for s in a),
    matched=len(a),
    sha256=hashlib.sha256(("\n".join(a) + "\n").encode()).hexdigest(),
    sample=a[:15],
    normal_map_diagnostic="typename Maker::destroy",
)
print(summary)
path = out / "paired.json"
if "--write" in sys.argv:
    out.mkdir(exist_ok=True)
    path.write_text(json.dumps(summary, indent=2) + "\n")
assert json.loads(path.read_text()) == summary
