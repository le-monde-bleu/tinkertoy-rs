"""Perturb three protocol units, never the selected business queue."""

import sys, subprocess, json, gzip
from pathlib import Path as P

sys.path.insert(0, "target/n25run")
from exclude import digest, ext, root

assert __debug__
a = sys.argv[1]
w = P("target/light25-" + a).resolve()
src = w / "source"
dest = root / ("inline-" + a)
exe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
files = ["src/contracts/" + s + ".rs" for s in ("transfer", "tickets", "request")]
clean = {p: P(p).read_bytes() for p in files}
assert all((src / p).read_bytes() == b for p, b in clean.items())
sites = {p: [] for p in files}
for line in subprocess.check_output([exe, *files], cwd=src, text=True).splitlines():
    if line.startswith("@"):
        p = line[1:]
        continue
    row, col, kind, fn = line.split()
    i = int(row) - 1
    if kind == "body":
        if p.endswith("request.rs"):
            prefix = "\n".join(clean[p].decode().splitlines()[:i])
            if "pub struct Ring<" not in prefix or "pub trait Source<" in prefix:
                continue
        sites[p].append((i, int(col), fn))
assert {s[2] for s in sites[files[-1]]} == {"push", "pop", "default"}
t = ext.targets[a]


def build(flags):
    ext.cargo(
        src / "examples/n15/pipeline",
        "build",
        "--release",
        "--frozen",
        "--target",
        t,
        *(["--features", ",".join(flags)] if flags else []),
        extra={"CARGO_TARGET_DIR": str(w / "cache")}
    )
    return digest(w / "cache" / t / "release/node")


cases = sorted(dest.glob("pipeline-*.json"))
assert len(cases) == 32
data = {"sites": sites, "probes": {}, "positive": {}}
controls = [[], ["shift"]]
before = [build(f) for f in controls]
try:
    for p, items in sites.items():
        lines = clean[p].decode().splitlines(keepends=True)
        for i, j, fn in sorted(items, reverse=True):
            assert lines[i][j] == "{"
            lines[i] = (
                lines[i][: j + 1]
                + " core::hint::black_box(725000733u32); "
                + lines[i][j + 1 :]
            )
        (src / p).write_bytes("".join(lines).encode())
    for flags, b in zip(controls, before):
        changed = build(flags)
        assert changed[".text"] != b[".text"]
        data["positive"][",".join(flags) or "default"] = [b, changed]
    for f in cases:
        row = json.loads(f.read_bytes())
        elf = w / (f.stem + ".elf")
        assert (
            gzip.decompress(f.with_suffix(".elf.gz").read_bytes()) == elf.read_bytes()
        )
        compared = build(row["features"])
        assert compared == digest(elf), f
        data["probes"][f.stem] = compared
        print(a, f.stem, flush=True)
finally:
    for p, b in clean.items():
        (src / p).write_bytes(b)
(root / ("cut-" + a + ".json")).write_text(
    json.dumps(data, indent=1) + "\n", newline="\n"
)
