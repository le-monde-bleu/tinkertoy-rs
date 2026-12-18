"""Lexical Rust SLOC audit. Run from a checkout containing the baseline commit."""

import csv, io, re, subprocess as sp, sys, tarfile
from pathlib import Path

base = "6defedb3699375580b0efddd0a2c7b974ac62aee"
roots = ["src", "examples/board", "ia32"]
out = Path("results/2026-12-18-safe")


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


stream = io.StringIO()
w = csv.writer(stream, lineterminator="\n")
w.writerow("version path sloc keyword_lines block_lines covered_lines spans".split())
archive = sp.check_output(["git", "archive", base, *roots])
with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
    old = {
        m.name: tar.extractfile(m).read().decode("utf-8-sig")
        for m in tar
        if m.name.endswith(".rs")
    }
new = {
    p.as_posix(): p.read_text(encoding="utf-8-sig")
    for r in roots
    for p in Path(r).rglob("*.rs")
}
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
        assert totals == [4309, 45, 73, 285]
record("unsafe.csv", stream.getvalue())
