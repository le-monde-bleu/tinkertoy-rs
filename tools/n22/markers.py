"""Test-only positive and negative controls in a separate tree. Never instrument measured images."""

from pathlib import Path as P
import sys, json, shutil, subprocess as sp, re, gzip

sys.path.insert(0, "tools/n10")
import external as ext

assert __debug__
a = sys.argv[1]
base = P("target/marks22-" + a).resolve()
src = base / "source"
out = P("results/open-assembly/n22/markers") / a
out.mkdir(exist_ok=True, parents=True)
for folder in (
    "src",
    "components",
    "assembly",
    "platforms",
    "apps",
    "systems",
    "examples/n15",
):
    shutil.copytree(
        folder,
        src / folder,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("target", "cargo-home", "downstream"),
    )
for f in ("Cargo.toml", "board.ld"):
    shutil.copyfile(f, src / f)
files = sorted(
    p.relative_to(src).as_posix()
    for p in src.rglob("*.rs")
    if not {"tests", "reference", "target", "cargo-home"}
    & set(p.relative_to(src).parts)
    and p.name not in ["build.rs", "audit.rs", "link.rs"]
)
exe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
lines = sp.check_output([exe, *files], cwd=src, text=True).splitlines()
sites = {}
edits = {}
constant = []
assert files and lines
for line in lines:
    if line.startswith("@"):
        name = line[1:]
        continue
    row, col, kind, func = line.split()
    label = f"{name}:{row}:{func}"
    if kind == "const":
        constant.append(label)
        continue
    key = 722000000 + len(sites)
    sites[str(key)] = label
    edits.setdefault(name, []).append((int(row) - 1, int(col), key))
for name, items in edits.items():
    p = src / name
    lines = p.read_text(encoding="utf8").splitlines(keepends=True)
    for row, col, key in sorted(items, reverse=True):
        line = lines[row]
        assert line[col] == "{", (name, row, col)
        lines[row] = (
            line[: col + 1] + f" core::hint::black_box({key}u32); " + line[col + 1 :]
        )
    p.write_text("".join(lines), encoding="utf8", newline="\n")
(out / "sites.json").write_text(
    json.dumps(dict(sites=sites, const=constant), indent=2) + "\n", newline="\n"
)
t = ext.targets[a]
d = base / "cache" / t / "release"
choices = {
    "pipeline": "dense,dynamic,multi,shift,slots",
    "sampler": "shift,external",
    "edge": "shift,external,cooperative",
    "gateway": "fmt",
    "actuator": "fixed",
    "monitor": "replace",
    "lifecycle": "bounded-sparse",
}
cases = [
    (r, "")
    for r in "pipeline monitor gateway sampler edge actuator thermal lifecycle".split()
] + list(choices.items())
for r, flags in cases:
    key = r + ("-alt" if flags else "")
    if "--alt" in sys.argv and not flags:
        continue
    if r == "lifecycle" and flags:
        line = next(
            l
            for l in P("tools/n4/recipes.txt").read_text().splitlines()
            if l.startswith("heap|")
        )
        (src / "systems/lifecycle/src/system.rs").write_text(
            line.split("|")[2] + "\n", newline="\n"
        )
    p = src / "examples/n15" / r
    ext.cargo(
        p,
        "rustc",
        "--release",
        "--frozen",
        "--target",
        t,
        *(["--features", flags] if flags else []),
        "--",
        "--emit=llvm-ir,link",
        extra={"CARGO_TARGET_DIR": str(base / "cache")},
    )
    (ll,) = [
        p
        for p in (d / "deps").glob("node-*.ll")
        if p.with_suffix("").read_bytes() == (d / "node").read_bytes()
    ]
    data = ll.read_bytes()
    keys = set(re.findall(rb"\bi32 (722\d{6})\b", data))
    assert keys and all(k.decode() in sites for k in keys)
    print(a, key, len(keys), flush=True)
    (out / (key + ".ll.gz")).write_bytes(gzip.compress(data, mtime=0))
