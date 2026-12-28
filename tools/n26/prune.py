"""Test both directions of Edge pruning in the measured build directory."""

from pathlib import Path as P
import sys, json, subprocess as sp, gzip

sys.path.insert(0, "target/n26run")
from exclude import digest, ext, root

assert __debug__
a = sys.argv[1]
t = ext.targets[a]
w = P("target/equal26-" + a).resolve()
src = w / "source"
control = "components/control/src/lib.rs"
files = [control] + [
    "src/contracts/" + k + ".rs" for k in ("transfer", "tickets", "request")
]
clean = {k: P(k).read_bytes() for k in files}
assert all((src / k).read_bytes() == b for k, b in clean.items())
split = next(
    i
    for i, line in enumerate(clean[control].splitlines())
    if b"pub struct ClosedSession" in line
)
exe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
sites = {"queue": [], "close": []}
for line in sp.check_output([exe, *files], cwd=src, text=True).splitlines():
    if line.startswith("@"):
        p = line[1:]
        continue
    row, col, kind, name = line.split()
    if kind == "body":
        side = "close" if p == control and int(row) - 1 > split else "queue"
        sites[side].append((p, int(row) - 1, int(col), name))


def build(flags):
    ext.cargo(
        src / "examples/n15/edge",
        "build",
        "--release",
        "--frozen",
        "--target",
        t,
        *(["--features", ",".join(flags)] if flags else []),
        extra={"CARGO_TARGET_DIR": str(w / "cache")},
    )
    return digest(w / "cache" / t / "release/node")


def load(mode, i):
    f = root / (mode + "-" + a) / f"edge-{i}.json"
    elf = w / "ref.elf"
    elf.write_bytes(gzip.decompress(f.with_suffix(".elf.gz").read_bytes()))
    return json.loads(f.read_bytes())["features"], digest(elf)


report = {"sites": sites}
for mode, other in [("close", "queue"), ("queue", "close")]:
    rows = {}
    try:
        for p, b in clean.items():
            lines = b.decode().splitlines(keepends=True)
            for k, i, j, fn in sorted(sites[other], reverse=True):
                if p == k:
                    assert lines[i][j] == "{"
                    lines[i] = (
                        lines[i][: j + 1]
                        + " core::hint::black_box(726000733u32); "
                        + lines[i][j + 1 :]
                    )
            (src / p).write_bytes("".join(lines).encode())
        flags, original = load(other, 12)
        positive = build(flags)
        assert positive[".text"] != original[".text"]
        for i in range(16):
            if mode == "close" and i & 2:
                continue
            flags, reference = load(mode, i)
            result = build(flags)
            assert reference == result, (mode, i)
            rows[str(i)] = result
            print(a, mode, i, flush=True)
        report[mode] = dict(probes=rows, positive=positive)
    finally:
        for p, b in clean.items():
            (src / p).write_bytes(b)
(root / ("prune-" + a + ".json")).write_text(
    json.dumps(report, indent=1) + "\n", newline="\n"
)
