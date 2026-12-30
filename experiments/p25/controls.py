"""Inject alternate values at application ports with release assertions."""

import subprocess as sp, tempfile
from pathlib import Path as P

assert __debug__
output = []
for kind in ["boot", "acceptance"]:
    with tempfile.TemporaryDirectory(prefix="tt25-", dir=P.home()) as tmp:
        args = ["rustc", "--edition=2021", "-O", "-C", "debug-assertions=no"]
        if kind == "acceptance":
            args += ["--cfg", 'feature="acceptance"']
        libs = []
        for name in ["sampler", "edge", "pipeline", "thermal", "lifecycle"]:
            path = P("apps", name, "src/lib.rs").resolve()
            sp.run(
                [*args, "--crate-name", name, "--crate-type=rlib", path],
                check=True,
                cwd=tmp,
            )
            libs += ["--extern", f"{name}=lib{name}.rlib"]
        sp.run(
            [
                *args,
                "--test",
                P("experiments/p25/contracts.rs").resolve(),
                *libs,
                "-o",
                "test.exe",
            ],
            check=True,
            cwd=tmp,
        )
        log = sp.run(
            [P(tmp) / "test.exe", "--test-threads=1"], text=True, capture_output=True
        )
        print(kind, log.stdout)
        assert log.returncode == 0 and "7 passed" in log.stdout
        output.append(kind + "\n" + log.stdout.strip())
P("experiments/p25/results/controls.txt").write_text(
    "\n".join(output) + "\n", newline="\n"
)
