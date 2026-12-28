"""Test EOL effects only in the disposable defaults driver copies after replay."""

from pathlib import Path as P
import gzip, sys, json, io, hashlib

sys.path[:0] = ["tools/n10", ".emu"]
import external as ext
from elftools.elf.elffile import ELFFile

assert __debug__
a = sys.argv[1]
root = P("target/defaults29-" + a).resolve()
source = root / "source"
out = P("target/eol30")
out.mkdir(exist_ok=True)
old = P(sys.argv[2])
if not old.exists():
    import zipfile

    spec = json.loads(zipfile.ZipFile(sys.argv[3]).read("eol/" + a + ".json"))
    for f in source.rglob("*"):
        if not f.is_file() or "cargo-home" in f.parts:
            continue
        rel = f.relative_to(source)
        t = old / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        b = f.read_bytes()
        if rel.as_posix() in spec:
            b = b.replace(b"\r\n", b"\n")
            if spec[rel.as_posix()] == "crlf":
                b = b.replace(b"\n", b"\r\n")
        t.write_bytes(b)
assert old.is_dir()
changes = {}
saved = {}
for p in source.rglob("*"):
    if not p.is_file() or "cargo-home" in p.parts:
        continue
    path = p.relative_to(source)
    b = p.read_bytes()
    c = (old / path).read_bytes()
    if b == c:
        continue
    assert b.replace(b"\r\n", b"\n") == c.replace(b"\r\n", b"\n")
    changes[path.as_posix()] = "crlf" if b"\r\n" in c else "lf"
    saved[p] = b
    p.write_bytes(c)
(out / (a + ".json")).write_text(json.dumps(changes, indent=2))
try:
    for r in ("gateway", "lifecycle"):
        d = root / "eol"
        target = ext.targets[a]
        ext.cargo(
            source / "examples/n15" / r,
            "build",
            "--frozen",
            "--release",
            "--target",
            target,
            extra={"CARGO_TARGET_DIR": str(d)},
        )
        # Rebuild at the previous path with identical source bytes and an empty cache.
        other = root / "same-source"
        ext.cargo(
            (old / "examples/n15" / r).resolve(),
            "build",
            "--frozen",
            "--release",
            "--target",
            target,
            extra={"CARGO_TARGET_DIR": str(other)},
        )
        (out / (a + "-" + r + ".old.gz")).write_bytes(
            gzip.compress((other / target / "release/node").read_bytes(), mtime=0)
        )
        x = (d / target / "release/node").read_bytes()
        (out / (a + "-" + r + ".elf.gz")).write_bytes(gzip.compress(x, mtime=0))
        before = gzip.decompress(
            (P("target/baseline29/ir") / ("29-" + a + "-" + r + ".elf.gz")).read_bytes()
        )

        def alloc(b):
            return {
                s.name: s.data()
                for s in ELFFile(io.BytesIO(b)).iter_sections()
                if s["sh_flags"] & 2
            }

        u, v = map(alloc, (before, x))
        assert (
            alloc(gzip.decompress((out / (a + "-" + r + ".old.gz")).read_bytes())) == u
        )
        print(
            a,
            r,
            len(changes),
            {
                k: sum(i != j for i, j in zip(u[k].replace(b"-open", b"-n030"), v[k]))
                for k in u
            },
            flush=True,
        )
finally:
    for f, b in saved.items():
        f.write_bytes(b)
