"""Run from the checkout root on the same host as the P10.13 baseline."""

import sys, tempfile, shutil, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/p1012")
from check import env, prepare, measure, sha, write, read
import run

run.pin = "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
arm = "thumbv7m-none-eabi"
folders = ["foundation", "systems/irrigation"]


def build_before(w):
    prepare(w)
    sp.run(
        [
            "cargo",
            "build",
            "--target-dir",
            "baseline-target",
            "--frozen",
            "--release",
            "-p",
            "tt-irrigation",
            "--features",
            "boot",
            "--bins",
            "--target",
            arm,
        ],
        cwd=w,
        env=env,
        check=True,
    )
    old = read(P("experiments/p1013/results/unified.json"))
    original = w / "baseline-target" / arm / "release/gateway"
    assert sha(original) == next(
        x["sha256"]
        for x in old["images"]
        if x["target"] == arm and x["role"] == "gateway"
    )
    shutil.copy(original, w / "before.elf")


def build_after(w):
    for d in folders:
        shutil.copytree(
            d, w / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("target")
        )
    assert not (w / "target").exists()
    tests = sp.check_output(
        ["cargo", "test", "--workspace", "--lib", "--tests", "--frozen"], cwd=w, env=env
    )
    (w / "out/host.txt").write_bytes(tests.replace(b"\r\n", b"\n"))
    measure(w, w / "out", "after")
    (w / "out/p9.json").unlink()
    for name, args in [
        (
            "clippy",
            [
                "clippy",
                "--workspace",
                "--lib",
                "--tests",
                "--frozen",
                "--no-deps",
                "--",
                "-D",
                "warnings",
            ],
        ),
        (
            "miri",
            [
                "+nightly-2025-02-01",
                "miri",
                "test",
                "--frozen",
                "-p",
                "tt-startup",
                "--lib",
            ],
        ),
    ]:
        log = sp.check_output(["cargo", *args], cwd=w, env=env, stderr=sp.STDOUT)
        (w / "out" / (name + ".txt")).write_bytes(
            log.replace(b"\r\n", b"\n").replace(str(w).encode(), b"<build>")
        )
    write(
        w / "out/sources.json",
        {
            p.relative_to(w).as_posix(): sha(p)
            for d in folders
            for p in (w / d).rglob("*.rs")
            if "target" not in p.parts
        },
    )


def perf(w):
    sp.run(
        [
            sys.executable,
            "-B",
            "experiments/phase1/perf.py",
            w,
            "--pair",
            w / "before.elf",
            "rtt",
            "guest",
        ],
        env=env,
        check=True,
    )


if __name__ == "__main__":
    dest = P(sys.argv[1])
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(prefix="gw1-", dir=P.home()) as tmp:
        w = P(tmp) / "clean"
        build_before(w)
        build_after(w)
        perf(w)
        shutil.copytree(w / "out", dest)
