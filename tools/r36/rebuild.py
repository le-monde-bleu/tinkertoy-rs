"""Reproduce R36 from the research worktree without reusing build output."""

import sys, os, subprocess as sp, shutil, json, hashlib, csv, platform
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "2406e9d7daecbd7908952d13e3b70be5c831fac7"
OUT = ROOT / "results/paper/r36"
OLD = Path("results/paper/r35")
groups = {
    "base": "baseline images routes",
    "arm": "arm extra history",
    "host": "host modules",
    "uart": "uart sdk repeat",
    "plat": "model platforms extension",
    "attr": "attribution exceptions",
}
jobs = {
    "cpp": "tools/cpp.py --uart",
    "idle": "tools/cpp.py --uart --resume-idle",
    "eval": "tools/cpp.py --eval",
    "cppEnd": "tools/cpp.py",
    **{k: "tools/route_a/regress15.py --r35 " + v for k, v in groups.items()},
    "last": "tools/route_a/regress15.py --r35 delivery check",
    "miriAll": "tools/r35/run35.py miri cases",
    "migration": "tools/r35/migrate.py",
    "newMiri": "tools/r35/build.py miri",
    "ext": "tools/r35/run35.py host clients features extensions",
    "ctrl": "tools/r35/control35.py",
    "down": "tools/r35/sampler35.py --record",
    "strong": "tools/r35/run35.py build trace",
    "ra": "tools/r35/replay.py audit arm --record",
    "ri": "tools/r35/replay.py ia32 --record",
    "frames": "tools/r35/frames35.py --record",
    "oracle": "tools/r35/build.py",
    "probe": "@/probe.py --record",
    "service": "@/ops.py",
    "short": "@/path36.py",
    "faults": "@/faults36.py",
    "timing": "tools/r35/run35.py time",
    "bench": "tools/r35/bench35.py",
    "recover": "tools/r35/recover35.py --record",
    "record": "@/verify_clean.py --record",
    "readback": "@/verify_clean.py",
}


def git(w, *args):
    return sp.check_output(
        ["git", "-C", str(w), "-c", "core.autocrlf=false", *args], encoding="utf8"
    ).strip()


def dump(name, data):
    (OUT / name).write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n", encoding="utf8"
    )


def setup(w):
    assert not w.exists() and w.parent == ROOT.parent
    sp.run(
        ["git", "-c", "core.autocrlf=false", "worktree", "add", "--detach", w, PIN],
        cwd=ROOT,
        check=True,
    )
    assert (
        git(w, "rev-parse", "HEAD") == PIN
        and not git(w, "status", "--porcelain")
        and not (w / "target").exists()
    )
    (w / "target").mkdir()
    assert (w / OLD).resolve() == w / OLD and (w / "target").resolve() == w / "target"
    (w / OLD).rename(w / "target/frozen35")
    (w / OLD).mkdir()
    # The preregistered digests are input, never reconstructed from measured code.
    shutil.copyfile(w / "target/frozen35/design.sha256", w / OLD / "design.sha256")
    (w / "target/initial36.txt").write_text(PIN + " clean no-target\n")
    for p in [
        "target/cc26",
        "target/xpack-arm-none-eabi-gcc-11.3.1-1.1",
        "target/xpack-qemu-arm-9.2.4-1",
    ]:
        shutil.copytree(ROOT / p, w / p)
    sp.run([sys.executable, HERE / "dependencies.py", ROOT], cwd=w, check=True)


def execute(w):
    for k, cmd in jobs.items():
        args = cmd.split()
        if args[0].startswith("@/"):
            args[0] = str(HERE / args[0][2:])
        with (w / "target" / (k + "36.log")).open("wb") as f:
            rc = sp.run(
                [sys.executable, "-u", *args],
                cwd=w,
                stdout=f,
                stderr=sp.STDOUT,
                env=dict(os.environ, PYTHONUTF8="1"),
            ).returncode
        (w / "target" / (k + "36.exit")).write_text(str(rc))
        if rc:
            raise RuntimeError(k)


def collect(w):
    assert git(w, "rev-parse", "HEAD") == PIN
    assert not git(w, "status", "--porcelain", "--", ".", ":(exclude)results/paper/r35")
    assert (w / "target/initial36.txt").read_text().strip() == PIN + " clean no-target"
    assert (w / "target/frozen35/sha256.json").read_bytes() == (
        ROOT / OLD / "sha256.json"
    ).read_bytes()
    assert (w / OLD / "design.sha256").read_bytes() == (w / "target/frozen35/design.sha256").read_bytes()
    inputs = json.loads((w / "target/pins36.json").read_bytes())
    assert inputs == json.loads((ROOT / "results/paper/r27/inputs.json").read_bytes())
    commands = []
    for k, cmd in jobs.items():
        prefix = (
            k if not (w / "target" / (k + "Final36.exit")).exists() else k + "Final"
        )
        code = w / "target" / (prefix + "36.exit")
        log = (w / "target" / (prefix + "36.log")).read_text(
            encoding="utf8", errors="replace"
        )
        if not code.exists():
            assert k in ("idle", "eval") and all(
                app + ".elf" in log for app in ("gateway", "monitor", "actuator")
            )
            assert (w / "target/cppEnd36.exit").read_text().strip() == "0"
        else:
            assert code.read_text().strip() == "0", k
        commands.append([k, "python -u " + cmd, 0])
        if k in ("record", "readback"):
            assert "snapshot PASS" in log and "18 groups, 59 commands PASS" in log
    assert (
        not OUT.exists()
    ), "Keep existing archives. Use another clean research worktree to collect again."
    OUT.mkdir(parents=True)
    dump("inputs.json", inputs)
    dump("commands.json", commands)
    versions = {
        "commit": PIN,
        "initial": "clean no-target",
        "other_tracked_changes": 0,
        "OS": platform.platform(),
        "Python": platform.python_version(),
    }
    for cmd in (
        "rustc -Vv",
        "cargo -V",
        "rustup target list --installed",
        "node -v",
        "cargo +nightly-2025-02-01 miri --version",
    ):
        versions[cmd] = sp.check_output(cmd.split(), cwd=w, encoding="utf8").strip()
    dump("environment.json", versions)
    shutil.copytree(w / OLD, OUT / "rebuild")
    shutil.copytree(w / "target/probes36", OUT / "probes")
    for k in ["record", "readback"]:
        prefix = (
            k if not (w / "target" / (k + "Final36.exit")).exists() else k + "Final"
        )
        lines = (
            (w / "target" / (prefix + "36.log")).read_text(encoding="utf8").splitlines()
        )
        (OUT / (k + ".txt")).write_text(
            "\n".join(
                x
                for x in lines
                if ("PASS" in x or "strict zero FAIL" in x) and not "\\" in x
            )
            + "\n",
            newline="\n",
        )
    print("Collected", len(commands), "jobs")


if __name__ == "__main__":
    assert __debug__
    w = Path(sys.argv[1]).resolve()
    assert w.parent == ROOT.parent and w != ROOT
    if "--collect" not in sys.argv:
        setup(w)
        execute(w)
    collect(w)
