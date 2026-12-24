"""Windows replay from repository root. Never overwrite historical archives."""

from pathlib import Path
import os, sys, shutil, subprocess as sp

ROOT = Path.cwd()
W = ROOT / "target/r38"
BASE = "df559da304782c264c9bf9b0d81d54325a965a83"


def run(*cmd, cwd=W):
    sp.run(
        cmd,
        cwd=cwd,
        check=True,
        env=dict(
            os.environ,
            PYTHONUTF8="1",
            PYTHONDONTWRITEBYTECODE="1",
            CARGO_NET_OFFLINE="true",
            CARGO_INCREMENTAL="0",
        ),
    )


def prepare(pins):
    if W.exists():
        raise FileExistsError(W)
    run("git", "clone", "--local", "-qn", ".", W, cwd=ROOT)
    run(
        "git",
        "-c",
        "core.autocrlf=false",
        "checkout",
        "-q",
        BASE,
        "--",
        ".",
        ":!results/paper/r35",
        ":!results/paper/r36",
        ":!src",
        ":!apps",
        ":!components",
        ":!platforms",
        ":!tools",
        ":!sdk",
    )
    for folder in "src apps components platforms tools sdk".split():
        shutil.copytree(
            folder, W / folder, ignore=shutil.ignore_patterns("target", "__pycache__")
        )
    for f in ["Cargo.toml", "Cargo.lock", "results/paper/r35/design.sha256"]:
        (W / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, W / f)
    (W / "target").mkdir(exist_ok=True)
    for k in ["cc26", "xpack-arm-none-eabi-gcc-11.3.1-1.1", "xpack-qemu-arm-9.2.4-1"]:
        src = (pins / "target" / k).resolve(strict=True)
        os_junction(src, W / "target" / k)
    run(sys.executable, "-B", "tools/r36/dependencies.py", pins)
    for args in ("--uart", "--uart --resume-idle", "--eval", ""):
        run(sys.executable, "-B", "tools/cpp.py", *args.split())


def os_junction(src, dest):
    sp.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "New-Item -ItemType Junction -Path $env:TT_LINK -Target $env:TT_SRC -ErrorAction Stop",
        ],
        env=dict(os.environ, TT_LINK=str(dest), TT_SRC=str(src)),
        check=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    action = sys.argv[1]
    if action == "prepare":
        prepare(Path(sys.argv[2]).resolve(strict=True))
    elif action == "regression":
        for group in (
            sys.argv[2:]
            or "baseline images routes arm host modules extra history uart sdk attribution repeat exceptions platforms extension model delivery check".split()
        ):
            run(
                sys.executable, "-B", "-u", "tools/route_a/regress15.py", "--r35", group
            )
    elif action == "miri":
        for cmd in [
            "tools/r35/run35.py miri cases",
            "tools/r35/migrate.py",
            "tools/r35/build.py miri",
        ]:
            run(sys.executable, "-B", *cmd.split())
    else:
        raise ValueError(action)
