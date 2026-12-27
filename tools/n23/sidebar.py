"""Optional historical control. Only consume pinned source files, no archive drivers."""

import hashlib, io, os, sys, subprocess as sp, zipfile
from pathlib import Path as P

assert __debug__
scratch = P("target/n23")
file = P(sys.argv[1]) if len(sys.argv) > 1 else next(P("..").glob("*1至6*.zip"))
sha = lambda b: hashlib.sha256(b).hexdigest()
assert (
    sha(file.read_bytes())
    == "e668c06f3f7fb004d294a235b7d22258988d7e3aef58b00425d78d6174286ae9"
)
base = zipfile.ZipFile(
    io.BytesIO(
        sp.check_output(
            [
                "git",
                "archive",
                "--format=zip",
                "83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4",
                "examples/n15",
                "src",
                "components",
                "systems",
                "apps",
                "assembly",
                "platforms",
                "Cargo.toml",
                "board.ld",
            ]
        )
    )
)
z = zipfile.ZipFile(file)
allowed = set(
    "examples/n15/pipeline/Cargo.toml examples/n15/edge/Cargo.toml examples/n15/edge/compact.rs examples/n15/edge/system.rs apps/pipeline/Cargo.toml apps/pipeline/src/lib.rs".split()
)
rows = []
for k in ("F", "R"):
    root = "external-4/sixth/" + k + "/"
    changed = set()
    dest = scratch / k
    dest.mkdir(exist_ok=False)
    for name in sorted(z.namelist()):
        if not name.startswith(root) or name.endswith("/"):
            continue
        rel = name[len(root) :]
        data = z.read(name)
        if rel not in base.namelist() or data.replace(b"\r", b"") != base.read(
            rel
        ).replace(b"\r", b""):
            changed.add(rel)
            assert k == "R" and rel in allowed
        dst = dest / rel
        assert dst.resolve().is_relative_to(dest.resolve())
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        rows.append(sha(data) + "  " + name)
    assert changed == (allowed if k == "R" else set())
(scratch / "sixth.sha256").write_text("\n".join(rows) + "\n", newline="\n")
for variant in ("F", "R", "off"):
    key = "arch23" + variant
    assert not P("target/" + key + "-arm").exists()
    s = (
        (scratch / "apps.py")
        .read_text()
        .replace('target/n23"', "target/n23/" + variant + '-run"')
        .replace("rebuild23-", key + "-")
    )
    s = s.replace(
        'src = work / "source"',
        'src = P("target/n23/' + ("F" if variant == "F" else "R") + '")',
    ).replace("\ncopy()\n", "\n")
    if variant == "off":
        s = s.replace("*opts,", '"--no-default-features", *opts,')
    driver = scratch / "archive_run.py"
    driver.write_text(s, encoding="utf8")
    sp.run(
        [sys.executable, "-B", driver, "arm", "pipeline,edge", "--defaults"],
        check=True,
        env=dict(
            os.environ, PYTHONUTF8="1", CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true"
        ),
    )
