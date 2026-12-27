"""Same driver as the relocated trial. Control only the absolute source location."""

from pathlib import Path as P
import os, sys, subprocess as sp, shutil

assert __debug__
tmp = P("target/n23")
driver = tmp / "aligned.py"
s = (
    (tmp / "apps.py")
    .read_text()
    .replace('target/n23"', 'target/n23/aligned"')
    .replace("rebuild23-", "aligned23-")
    .replace("n23-defaults", "n23-aligned")
)
s = (
    s.replace('src = work / "source"', 'src = P("target/defaults22-"+a+"/source")')
    .replace("\ncopy()\n", "\n")
    .replace(
        'extra={"CARGO_TARGET_DIR": str(path)}',
        'extra={"CARGO_TARGET_DIR": str(path),"CARGO_HOME":str((work/"home").resolve())}',
    )
)
driver.write_text(s, encoding="utf8")


def files(root):
    return {
        f.relative_to(root): f.read_bytes()
        for f in root.rglob("*")
        if f.is_file() and "cargo-home" not in f.parts
    }


for a in ("arm", "ia32"):
    source = P("target/rebuild23-" + a + "/source")
    aligned = P("target/defaults22-" + a + "/source")
    if not aligned.exists():
        shutil.copytree(source, aligned, ignore=shutil.ignore_patterns("cargo-home"))
    assert files(source) == files(aligned)
    assert not P("target/aligned23-" + a).exists()
    assert not P("target/n4-n23-aligned-" + a).exists()
    sp.run(
        [sys.executable, "-B", driver, a, "--defaults"],
        env=dict(
            os.environ, PYTHONUTF8="1", CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true"
        ),
        check=True,
    )
