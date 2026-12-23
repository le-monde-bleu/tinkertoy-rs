"""Rebuild the frozen experiment in a second worktree. Run from the integration root."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tarfile

PIN = "c0cd8ac0389da9dfae55942e7881b588b7729973"
ROOT = Path("results/paper/r27")
OLD = Path("results/paper/r26")
COMMANDS = {
    "pre": ["tools/paper/run26.py"],
    "cpp": [
        "tools/cpp.py --uart",
        "tools/cpp.py --uart --resume-idle",
        "tools/cpp.py --eval",
        "tools/cpp.py",
    ],
    "baseline": ["tools/route_a/regress15.py --r26 baseline images sdk repeat"],
    "arm": ["tools/route_a/regress15.py --r26 arm modules extra"],
    "history": ["tools/route_a/regress15.py --r26 history uart attribution exceptions"],
    "routes": ["tools/route_a/regress15.py --r26 routes host"],
    "platforms": ["tools/route_a/regress15.py --r26 platforms extension model"],
    "ext": ["tools/paper/run26.py --extensions"],
    "matched": [
        "tools/paper/build26.py",
        "tools/paper/measure26.py --trace",
        "-X utf8 tools/paper/test26.py",
    ],
    "clients": ["tools/paper/run26.py --clients", "tools/paper/run26.py --features"],
    "hist26": ["tools/paper/build26.py --history"],
    "diag": ["{release27}/uart.py --capture"],
    "finish": [
        "tools/route_a/regress15.py --r26 delivery check",
        "tools/paper/measure26.py --time",
        "tools/paper/run26.py --record",
        "tools/paper/run26.py",
    ],
}


def git(w, *args):
    return sp.check_output(["git", "-C", w, *args], text=True).strip()


def requirements(w):
    lock = json.loads((w / "target/ia32/package-lock.json").read_bytes())
    pkg = json.loads((w / "target/ia32/node_modules/v86/package.json").read_bytes())
    assert pkg["version"] == "0.5.494+g3d290f2"
    assert lock["packages"]["node_modules/v86"]["version"] == "0.5.494"
    pins = json.loads((w / "results/paper/r22/pins.json").read_bytes())
    files = [
        "target/ia32/" + p
        for p in [
            "package-lock.json",
            "node_modules/v86/package.json",
            "seabios.bin",
            "node_modules/v86/build/v86.wasm",
            "node_modules/v86/build/libv86.mjs",
        ]
    ]
    files += ["target/cc26/ziglang/zig.exe", ".emu/elftools/__init__.py"]
    for pattern in [
        "xpack-arm-*/bin/arm-none-eabi-g++.exe",
        "xpack-qemu-*/bin/qemu-system-arm.exe",
    ]:
        files.append(next((w / "target").glob(pattern)).relative_to(w).as_posix())
    for name, pin in pins["cpp"].items():
        path = "target/ref/" + name + ".tar"
        with tarfile.open(w / path) as t:
            assert t.pax_headers["comment"] == pin
            for m in t:
                if m.isfile():
                    assert (
                        w / "target/ref" / name / m.name
                    ).read_bytes() == t.extractfile(m).read(), m.name
        files.append(path)
    return {
        p: hashlib.file_digest((w / p).open("rb"), "sha256").hexdigest() for p in files
    }


def setup(w):
    assert not w.exists()
    sp.run(
        ["git", "-c", "core.autocrlf=false", "worktree", "add", "--detach", w, PIN],
        check=True,
    )
    assert not git(w, "status", "--porcelain")
    # Only tools, dependency files, and source archives. No firmware or build caches.
    for path in [
        ".emu",
        "target/cc26",
        "target/ia32/node_modules",
        *[p.as_posix() for p in Path("target").glob("xpack-*") if p.is_dir()],
    ]:
        shutil.copytree(path, w / path)
    for name in ("seabios.bin", "package-lock.json", "package.json"):
        shutil.copyfile(Path("target/ia32") / name, w / "target/ia32" / name)
    (w / "target/ref").mkdir()
    for p in Path("target/ref").glob("*.tar"):
        shutil.copyfile(p, w / p)
        with tarfile.open(w / p) as t:
            t.extractall(w / p.with_suffix(""), filter="data")
    inputs = requirements(w)
    if (ROOT / "inputs.json").exists():
        assert inputs == json.loads((ROOT / "inputs.json").read_bytes())
    for group, commands in COMMANDS.items():
        with (w / "target" / (group + ".log")).open("wb") as f:
            for command in commands:
                command = command.replace(
                    "{release27}", str(Path(__file__).resolve().parent)
                )
                print(group, command, flush=True)
                proc = sp.run(
                    [
                        sys.executable,
                        *(
                            command.rsplit(" ", 1)
                            if group == "diag"
                            else command.split()
                        ),
                    ],
                    cwd=w,
                    stdout=f,
                    stderr=sp.STDOUT,
                )
                if proc.returncode:
                    f.write(f"\nEXIT={proc.returncode}\n".encode())
                    proc.check_returncode()
            f.write(b"\nEXIT=0\n")
        if group == "pre":
            (w / OLD).rename(w / "target/frozen26")
            (w / OLD).mkdir()


def collect(w):
    assert git(w, "rev-parse", "HEAD") == PIN
    assert not git(w, "status", "--porcelain", "--", ".", ":(exclude)results/paper/r26")
    assert (w / "target/frozen26/sha256.json").read_bytes() == sp.check_output(
        ["git", "show", f"{PIN}:{OLD.as_posix()}/sha256.json"]
    )
    records = {}
    for name, cmds in COMMANDS.items():
        log = (w / "target" / (name + ".log")).read_bytes()
        assert log.strip().endswith(b"EXIT=0"), name
        if name == "pre":
            assert b"R26 PASS 1147" in log
        if name == "finish":
            assert log.count(b"R26 PASS") == 2
        records[name] = {"commands": ["python " + c for c in cmds], "exit": 0}
    inputs = requirements(w)
    ROOT.mkdir(exist_ok=True, parents=True)
    shutil.copytree(w / OLD, ROOT / "rebuild")
    import uart

    uart.archive(w / "target/diagnostic27", ROOT / "uart")
    for name, data in [
        ("inputs", inputs),
        ("commands", dict(source=PIN, groups=records)),
    ]:
        (ROOT / (name + ".json")).write_text(
            json.dumps(data, indent=2) + "\n", newline="\n"
        )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["rebuild", "collect"])
    ap.add_argument("worktree", type=Path)
    args = ap.parse_args()
    (setup if args.mode == "rebuild" else collect)(args.worktree.resolve())
