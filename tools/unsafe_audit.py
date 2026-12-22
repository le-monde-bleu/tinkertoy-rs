"""Lexical Rust SLOC audit. Run from a checkout containing the baseline commit."""

import csv, io, re, subprocess as sp, sys, tarfile
from pathlib import Path

base = "6defedb3699375580b0efddd0a2c7b974ac62aee"
roots = ["src", "examples/board", "ia32"]
safe = "514cd33f71547ddd0695f52873d47badb975d1af"
historical = "--safe" in sys.argv
opt = "9dd8b9dcccd0cad04a28a85f6ff10c52e7159ea3"
previous = "--opt" in sys.argv
checks = "--checks" in sys.argv
p4_base = "6d9075ecea77bd0b63fa785204cecf5ff82a8205"
libs = ["components", "foundation", "interfaces"]
r9 = "3abd38a3b7487e1a3522cc991fa740f4da0c43f1"
out = Path("results") / (
    "2026-12-18-safe"
    if historical
    else (
        "2026-12-18-opt"
        if previous
        else "2026-12-19-checks" if checks else "2026-12-19-tick"
    )
)


if not (historical or previous or checks):
    out = Path("results/architecture-p4/audit")


def count(raw):
    # This source set contains no nested block comments or raw literals with
    # embedded quotes. Remove strings before balancing macro and block braces.
    code = re.sub(
        r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*',
        lambda m: ('""' if m[0].startswith('"') else "") + "\n" * m[0].count("\n"),
        raw,
        flags=re.S,
    )
    lines = code.splitlines()
    sloc = {i for i, s in enumerate(lines, 1) if s.strip()}
    hits = set()
    blocks = set()
    covered = set()
    spans = []
    for match in re.finditer(r"\bunsafe\b", code):
        i = code.count("\n", 0, match.start()) + 1
        hits.add(i)
        tail = code[match.end() :].lstrip()
        if tail.startswith('extern "" fn()'):  # handler type, no body
            continue
        assert re.match(r'(?:\{|fn |impl |extern "" fn )', tail), tail[:40]
        j = code.index("{", match.end())
        depth = 1
        while depth:
            j += 1
            depth += (code[j] == "{") - (code[j] == "}")
        k = code.count("\n", 0, j) + 1
        ids = sloc.intersection(range(i, k + 1))
        if tail.startswith("{"):
            blocks.update(ids)
        covered.update(ids)
        spans.append(f"{i}-{k}")
    return [len(sloc), len(hits), len(blocks), len(covered), ";".join(spans)]


def record(file, data):
    path = out / file
    if "--write" in sys.argv:
        out.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf8", newline="\n")
    assert path.read_text(encoding="utf8") == data, path


def snapshot(revision):
    archive = sp.check_output(
        [
            "git",
            "archive",
            revision,
            *roots,
            *(
                [
                    *libs,
                    "platforms",
                    "boards",
                    "api",
                    "protocol",
                    "applications",
                    "bindings",
                    "examples/lifecycle.rs",
                    "examples/gateway.rs",
                    "examples/sensor.rs",
                    "examples/actuator.rs",
                ]
                if revision == p4_base
                else []
            ),
        ]
    )
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        return {
            m.name: tar.extractfile(m).read().decode("utf-8-sig")
            for m in tar
            if m.name.endswith(".rs")
        }


if __name__ == "__main__":
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        "version path sloc keyword_lines block_lines covered_lines spans".split()
    )

    if not historical:
        base = safe if previous else opt if checks else p4_base
    old = snapshot(base)
    new = (
        snapshot(safe)
        if historical
        else (
            snapshot(opt)
            if previous
            else (
                snapshot(r9)
                if checks
                else {
                    p.as_posix(): p.read_text(encoding="utf-8-sig")
                    for r in [
                        "src",
                        "ia32",
                        "systems",
                        *libs,
                        "platforms",
                        "boards",
                        "api",
                        "protocol",
                        "applications",
                        "bindings",
                    ]
                    for p in Path(r).rglob("*.rs")
                    if "target" not in p.parts
                }
            )
        )
    )
    for version, files in [(base, old), ("after", new)]:
        rows = []
        for name, raw in sorted(files.items()):
            data = count(raw)
            w.writerow([version, name, *data])
            rows.append(data[:4])
        totals = list(map(sum, zip(*rows)))
        w.writerow([version, "TOTAL", *totals, ""])
        print(version, totals, round(100 * totals[-1] / totals[0], 3))
        if files is old:
            assert totals == (
                [4309, 45, 73, 285]
                if historical
                else (
                    [5431, 59, 56, 90]
                    if base == p4_base
                    else [4448 if previous else 4471, 58, 63, 103]
                )
            )
            limits = dict(zip(sorted(files), rows))
        elif not historical:
            if base == p4_base:
                for dest, src in [
                    ("common/arm/mod", "examples/board/mod"),
                    ("common/pc/mod", "ia32/apps"),
                    ("lifecycle/arm", "examples/lifecycle"),
                ]:
                    limits["systems/" + dest + ".rs"] = limits[src + ".rs"]
                # The Gateway mapper moved out of board/mod.rs. Cap the sum.
                shared = [
                    counts
                    for name, counts in zip(sorted(files), rows)
                    if name
                    in ("systems/common/arm/mod.rs", "systems/gateway/workers.rs")
                ]
                limits["systems/gateway/workers.rs"] = cap = limits[
                    "examples/board/mod.rs"
                ]
                assert all(
                    n <= c for n, c in zip(list(map(sum, zip(*shared)))[1:], cap[1:])
                )
            for name, counts in zip(sorted(files), rows):
                limit = limits.get(name, [0] * 4)
                assert all(n <= cap for n, cap in zip(counts[1:], limit[1:])), name
    record(
        "unsafe.csv" if historical or previous or base == p4_base else "modules.csv",
        stream.getvalue(),
    )
