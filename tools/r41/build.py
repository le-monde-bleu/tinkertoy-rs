"""From the R41 disposable root, build two otherwise identical exit policies."""

from pathlib import Path
import sys, tempfile, subprocess as sp

sys.path[:0] = ["tools/route_a", "sdk", ".emu"]
import model21 as m

with tempfile.TemporaryDirectory(dir="target") as d:
    src = Path(d) / "custom"
    sp.run([sys.executable, "sdk/compose.py", "new", "lifecycle", src], check=True)
    for case in ["terminate", "kill"]:
        config = m.config({"exit": case})
        (src / "system.toml").write_text(m.manifest(config))
        for arch in ["arm", "ia32"]:
            m.run(
                src,
                Path("target/observe41/lifecycle.elf"),
                arch,
                Path("target/frames41") / case / arch,
                m.oracle(config["scheduler"]),
            )
            print(case, arch, "PASS", flush=True)
