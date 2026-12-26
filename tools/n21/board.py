"""Isolated Cargo builds and two-port execution. No target implementation generated here."""

from pathlib import Path as P
import json, sys, subprocess as sp, shutil, os, hashlib

sys.path[:0] = ["tools/n12", "tools/n14"]
import observe as obs
import external as ext

assert __debug__
a, stage = sys.argv[1:]
target = obs.targets[a]
out = obs.out = P("results/open-assembly/n21/review")
root = P("target/n21") / ("kit-" + a)
p = root / "examples/n14/level"
pin = P("host/contract-check/open.tsv")
receipt = pin.parent / "review" / (target + ".txt")


out.mkdir(parents=True, exist_ok=True)


def write(name, data):
    (out / (a + "-" + name + ".json")).write_text(
        json.dumps(data, indent=2) + "\n", newline="\n"
    )


def copy(f):
    (root / f).parent.mkdir(parents=True, exist_ok=True)
    if not (root / f).exists() or (root / f).read_bytes() != f.read_bytes():
        shutil.copyfile(f, root / f)


def install():
    inputs = (
        P("host/contract-check/open.rs")
        .read_text()
        .split('const INPUTS: &str = "')[1]
        .split('"')[0]
        .split()
    )
    inventory = {}
    for item in inputs:
        d = P(item)
        for f in [d] if d.is_file() else d.rglob("*"):
            if f.is_file() and "target" not in f.parts:
                copy(f)
                inventory[f.as_posix()] = hashlib.sha256(
                    f.read_bytes().replace(b"\r\n", b"\n")
                ).hexdigest()
    write("inputs", inventory)
    for f in (pin, *receipt.parent.glob("*.txt")):
        copy(f)


def build(mode, expected, reason="", extra=None):
    flags = ["--features", mode] if mode != "default" else []
    args = [
        ext.rust / "cargo.exe",
        "build",
        "--frozen",
        "--release",
        "--target",
        target,
        "--message-format=json-render-diagnostics",
        *flags,
    ]
    env = (
        ext.env
        | {
            "CARGO_HOME": str((root / "target/cargo-home").resolve()),
            "CARGO_TARGET_DIR": str((root / "target/build").resolve()),
        }
        | (extra or {})
    )
    r = sp.run(
        args,
        cwd=p,
        env=env,
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        errors="replace",
    )
    if reason:
        assert r.returncode == 101 and reason in r.stdout, (mode, r.stdout[-1100:])
        return {"exit": 101, "reason": reason}
    assert not r.returncode, (mode, r.stdout[-1400:])
    lines = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    dirs = [
        P(v["out_dir"])
        for v in lines
        if v.get("reason") == "build-script-executed"
        and (P(v["out_dir"]) / "decision.txt").exists()
    ]
    (d,) = dirs
    report = (d / "decision.txt").read_text()
    binding = (d / "binding.rs").read_text()
    assert report.split()[0] == target and "ready=" + expected in report, (mode, report)
    assert ("CheckedReady" in binding) == expected.startswith("keep")
    return dict(exit=0, report=report, binding=binding)


def boot(mode, expected):
    v = build(mode, expected)
    image = root / "target/build" / target / "release/level"
    key = "n14-" + stage + "-" + mode.replace(",", "-")
    print(a, mode, v["report"], flush=True)
    v.update(obs.run(a, key, image, False, True))
    if stage == "run" and mode == "auto":
        write("wrap", obs.run(a, key + "-wrap", image, False, True, 43, False))
    return v


install()
if stage == "review":
    # An observation is never permission. Keep the already reviewed trace intact.
    out = obs.out = root / "target/candidate"
    out.mkdir(parents=True, exist_ok=True)
    (root / pin).write_bytes(b"")
    write("review", boot("full", "keep:unmatched"))
elif stage == "run":
    images = {}
    for m, expect in [
        ("default", "keep:explicit"),
        ("full", "keep:explicit"),
        ("auto", "omit"),
        ("manual", "omit"),
        ("manual,ready", "keep:explicit"),
    ]:
        images[m] = boot(m, expect)
        write("images", images)
elif stage == "drift":
    from drift import test

    test(root, build, write, pin, receipt)
else:
    raise ValueError(stage)
