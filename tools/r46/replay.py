"""Serial reproduction on Windows. Invocation: python -B tools/r46/replay.py NEW_DIR PINS."""

from pathlib import Path
import sys, subprocess as sp, os, zipfile
from legacy import REV

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "tools/r46"
PY = sys.executable
OLD = "6ab3f0e4372546619b2c816e57063401ff15431b"
ENV = dict(
    os.environ,
    PYTHONDONTWRITEBYTECODE="1",
    CARGO_NET_OFFLINE="true",
    CARGO_INCREMENTAL="0",
    PYTHONUTF8="1",
)


def verify36(w):
    old = w / "target/r36-check"
    old.mkdir()
    source = w / "target/source36.zip"
    sp.run(
        [
            "git",
            "archive",
            "--format=zip",
            "-o",
            source,
            OLD,
            "src",
            "tools",
            "sdk",
            "tests",
            "components",
            "platforms",
            "apps",
            "Cargo.lock",
            "Cargo.toml",
            "board.ld",
            "results/paper/r36",
            "results/paper/r35",
            "results/paper/r27/inputs.json",
            "results/paper/r22/pins.json",
            "results/paper/r31/*.csv",
            "results/paper/r28/paired.csv",
            "results/paper/r28/matched/ia32",
            "results/paper/r28/sha256.json",
        ],
        cwd=w,
        check=True,
    )
    with zipfile.ZipFile(source) as z:
        z.extractall(old)
    env = dict(
        ENV,
        GIT_DIR=str(w / ".git"),
        GIT_WORK_TREE=str(old),
        PYTHONPATH=str(w / "target/r44/.emu"),
    )
    with (w / "target/verify36.log").open("wb") as f:
        sp.run(
            [PY, "-B", "tools/r36/verify36.py"],
            cwd=old,
            env=env,
            stdout=f,
            stderr=sp.STDOUT,
            check=True,
        )
    (w / "target/verify36.exit").write_text("0\n")


def main(w, pins):
    if w.exists():
        raise FileExistsError(w)
    sp.run(
        ["git", "clone", "--local", "-qn", "-c", "core.autocrlf=false", ROOT, w],
        check=True,
    )
    sp.run(["git", "checkout", "-q", "--detach", REV], cwd=w, check=True)
    assert not sp.check_output(["git", "status", "--porcelain"], cwd=w)
    t = w / "target"
    t.mkdir()
    z = t / "r44"

    def task(name, *args, cwd=w):
        print(name, flush=True)
        with (t / (name + ".log")).open("wb") as f:
            r = sp.run([PY, "-B", *args], cwd=cwd, env=ENV, stdout=f, stderr=sp.STDOUT)
        (t / (name + ".exit")).write_text(str(r.returncode) + "\n")
        r.check_returncode()

    adapter = "tools/r44/replay.py"
    task(
        "prep",
        "-c",
        "import sys,pathlib;sys.path.insert(0,'tools/r44');import replay;replay.BASE=sys.argv[1];replay.prepare(pathlib.Path(sys.argv[2]))",
        REV,
        pins,
    )
    verify36(w)
    task("host45", "tools/r45/host.py")
    for group in ("regression", "miri", "grants", "client-tests", "samples"):
        task(group, adapter, group)
    task("legacy", D / "legacy.py")
    sp.run(
        ["rustc", "--edition", "2021", D / "identity.rs", "-o", t / "identity46.exe"],
        cwd=w,
        check=True,
    )
    for c in ("gateway", "heap", "buddy_heap", "bitmap_heap", "retain"):
        for mode in ("stable", "identity", "fixed"):
            task(
                mode + "-" + c,
                D / "stable.py",
                c,
                *([] if mode == "stable" else ["--" + mode])
            )
    task("ir", D / "ir.py")
    # The heap IRQ probe consumes the model suite's image.
    for role in ("pipeline", "lifecycle"):
        for arch in ("arm", "ia32"):
            task(role + "-" + arch, D / "cross.py", role, arch, cwd=z)
    task("frames", adapter, "frames")
    task("applications", w / "tools/r44/applications.py", cwd=z)
    task("idle", w / "tools/r45/thermal.py", "idle", cwd=z)
    for name in ("metadata", "baseline"):
        task(name + "46", D / "baseline.py", name, cwd=z)
    # trace19 rebuilds sp.dll. On Windows it must finish before any paired user starts.
    for r in ("monitor", "actuator", "gateway"):
        task(r, D / "batches.py", r, cwd=z)
    print("Independent replay finished. Run capture.py in the review checkout.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(strict=True))
