"""Rebuild unmodified and corrected C++ references outside the working tree."""

import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path as P

root = P.cwd()
tool = (
    root / "../tinkertoy-rs/target/xpack-arm-none-eabi-gcc-11.3.1-1.1/bin"
).resolve()
env = dict(os.environ, PATH=str(tool) + os.pathsep + os.environ["PATH"])
dest = P(sys.argv[1]) / "out/cpp-build.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


results = {
    "compiler": subprocess.check_output(
        ["arm-none-eabi-g++.exe", "--version"],
        env=env,
        text=True,
        executable=tool / "arm-none-eabi-g++.exe",
    ).splitlines()[0]
}
with tempfile.TemporaryDirectory(dir=P.home(), prefix="p10-cpp-") as temp:
    w = P(temp)
    shutil.copytree(
        root / "../tinkertoy-rs/target/ref",
        w / "target/ref",
        ignore=shutil.ignore_patterns("*.tar", "EmulationController"),
    )
    for flags in [[], ["--uart", "--resume-idle"]]:
        subprocess.run(
            [sys.executable, "-B", root / "experiments/tools/cpp.py", *flags],
            cwd=w,
            env=env,
            check=True,
        )
        for role in ("monitor", "actuator", "gateway"):
            p = w / "target" / ("cpp-uart-idle" if flags else "cpp") / (role + ".elf")
            prefix = "cpp-uart-idle" if role == "actuator" else "cpp-uart"
            ref = (
                root
                / "results/2026-12-18-acceptance/accept-apps"
                / (prefix + "-" + role + ".elf")
                if flags
                else root / "results/2026-12-18" / ("cpp-" + role + ".elf")
            )
            results[ref.name] = dict(original=sha(ref), rebuilt=sha(p))
dest.write_text(json.dumps(results, indent=2) + "\n")
assert all(v["original"] == v["rebuilt"] for k, v in results.items() if k != "compiler")
