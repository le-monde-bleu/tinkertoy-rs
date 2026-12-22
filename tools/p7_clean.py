"""Create an isolated checkout with offline inputs only. Run from the repository root."""
from pathlib import Path
import hashlib
import shutil
import subprocess as sp
import sys

REV = "a53a4780de91956c0d045cb0721c129e457f9736"


def inputs():
    fixed = ["ia32/bridge.mjs", "tools/audit/run.py", "tools/round12/arm.py",
             "tools/p1.py", "tools/p2_baseline.py", "tools/p4_isolated.py",
             "tools/system_build.py", "tools/unsafe_audit.py",
             "systems/common/arm/events.rs", "systems/common/arm/mod.rs",
             "systems/common/pc/app_events.rs", "systems/common/pc/mod.rs"]
    paths = [*map(Path, fixed), *Path("tools").glob("p7*.py")]
    for directory in ("extensions/developer", "systems/thermal"):
        paths.extend(p for p in Path(directory).rglob("*")
                     if "target" not in p.parts and p.suffix in (".toml", ".rs", ".lock"))
    return sorted(paths)


def manifest():
    return {p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in inputs()}


def prepare(dst):
    if dst.exists():
        raise FileExistsError(dst)
    sp.run(["git", "clone", "--local", "--no-hardlinks", "--no-checkout", ".", dst], check=True)
    sp.run(["git", "checkout", "--detach", REV], cwd=dst, check=True)
    assert not sp.check_output(["git", "status", "--porcelain"], cwd=dst)
    for item in [".emu", "target/xpack-*", "target/ref", "target/ia32/node_modules",
                 "target/ia32/seabios.bin", "target/ia32/package*.json",
                 "target/rtos/freertos", "target/rtos/zephyr-6*", "target/rtos/cmsis",
                 "target/rtos/python"]:
        sources = list(Path().glob(item))
        if not sources:
            raise FileNotFoundError(item)
        for path in sources:
            if path.is_dir():
                shutil.copytree(path, dst / path, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.o", "*.elf", "*.ram") if path == Path("target/ref") else shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copyfile(path, dst / path)
    for path in inputs():
        (dst / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst / path)
    print("clean inputs ready", dst)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("use a new destination directory")
    prepare(Path(sys.argv[1]))
