"""Single change vs default: block the child and have its parent kill it."""

import sys
import shutil
import tempfile
import subprocess as sp
from pathlib import Path

sys.path.insert(0, "tools/route_a")
from model21 import run, oracle, config, manifest

if __name__ == "__main__":
    assert __debug__
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        src = Path(tmp) / "custom"
        sp.run([sys.executable, "sdk/compose.py", "new", "lifecycle", src], check=True)
        spec = config(dict(exit="kill"))
        (src / "system.toml").write_text(manifest(spec))
        for arch in ("arm", "ia32"):
            dest = Path("results/paper/r30/kill") / arch
            run(
                src,
                Path("target/kill30/lifecycle.elf"),
                arch,
                dest,
                oracle(spec["scheduler"]),
            )
            print("PASS", arch, dest)
