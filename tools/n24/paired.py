"""Rebuild both sides under one identical absolute directory per architecture."""

from pathlib import Path as P
import hashlib, io, sys, json, subprocess as sp, zipfile

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board

assert __debug__
a = sys.argv[1]
target = ext.targets[a]
archive = P("results/open-assembly")
base = "1cc5ddafbd2e625eccaa2f04e23c44f04c2561c0"
root = P("target/paired0024-" + a).resolve()
root.mkdir(exist_ok=False)
src = root / "source"
folders = "src components assembly platforms apps systems examples/n15 Cargo.toml board.ld".split()
z = zipfile.ZipFile(
    io.BytesIO(sp.check_output(["git", "archive", "--format=zip", base, *folders]))
)


def digest(b):
    return hashlib.sha256(b).hexdigest()


rows = {}
for label in ("22", "24"):
    for f in z.namelist():
        if f.endswith("/") or "downstream" in P(f).parts:
            continue
        p = src / f
        content = z.read(f) if label == "22" else P(f).read_bytes()
        if p.exists() and p.read_bytes() == content:
            continue
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(content)
    cache = root / ("cache" + label)
    for r in "pipeline sampler edge monitor actuator thermal gateway lifecycle".split():
        ext.cargo(
            src / "examples/n15" / r,
            "build",
            "--frozen",
            "--release",
            "--target",
            target,
            extra={"CARGO_TARGET_DIR": str(cache)},
        )
        elf = (cache / target / "release/node").read_bytes()

        def parts(data):
            return {
                s.name: [s["sh_addr"], s.data_size, s["sh_flags"], digest(s.data())]
                for s in board.ELFFile(io.BytesIO(data)).iter_sections()
                if s["sh_flags"] & 2
            }

        obj = parts(elf)
        run = json.loads(
            next(
                (archive / ("n" + label) / ("defaults-" + a)).glob(r + "-*.json")
            ).read_bytes()
        )
        assert {k: v[1] for k, v in obj.items()} == run["sections"], (
            label,
            r,
            obj,
            run["sections"],
        )
        rows.setdefault(r, {})[label] = dict(sha=digest(elf), sections=obj)
        print(label, a, r, flush=True)
for role, rec in rows.items():
    first, second = (rec[k]["sections"] for k in ("22", "24"))
    rec["changed"] = [k for k in first if first[k] != second[k]]
    if role not in ("edge", "pipeline", "sampler"):
        assert not rec["changed"], role
(archive / "n24" / ("paired-" + a + ".json")).write_text(
    json.dumps(rows, indent=1) + "\n", newline="\n"
)
