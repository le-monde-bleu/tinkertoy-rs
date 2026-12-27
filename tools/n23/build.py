"""Run from repository root in a fresh, pinned checkout. No changes to N22 drivers."""

from pathlib import Path as P
import subprocess as sp, sys, os

assert __debug__
env = dict(
    os.environ,
    PYTHONUTF8="1",
    PYTHONDONTWRITEBYTECODE="1",
    CARGO_INCREMENTAL="0",
    CARGO_NET_OFFLINE="true",
)
assert sp.check_output(["git", "rev-parse", "HEAD:examples/n15"]) == sp.check_output(
    ["git", "rev-parse", "1cc5ddaf:examples/n15"]
)
scratch = P("target/n23")
scratch.mkdir(parents=True, exist_ok=False)
driver = scratch / "apps.py"
driver.write_text(
    P("tools/n21/apps.py")
    .read_text()
    .replace("results/open-assembly/n21", "target/n23")
    .replace("defaults21-", "rebuild23-")
    .replace("n21-defaults", "n23-defaults"),
    encoding="utf8",
)
for arch in ("arm", "ia32"):
    assert not P("target/rebuild23-" + arch).exists()
    assert not P("target/n4-n23-defaults-" + arch).exists()
    sp.run([sys.executable, "-B", driver, arch, "--defaults"], check=True, env=env)
