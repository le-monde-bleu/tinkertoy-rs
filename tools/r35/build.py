"""An isolated consumer of R31 controls. Never modify the kernel or provider in place."""

import sys, subprocess as sp, shutil, tempfile, hashlib
from pathlib import Path
from run35 import copy, ROOT

HERE = Path("tools/r35")
BIN = Path("target/r35-bins")
BIN.mkdir(parents=True, exist_ok=True)


def once(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b)


def read(f):
    return Path(f).read_text(encoding="utf8")


def generate(case, bug=""):
    src = read("tools/r31/oracle.rs").split("fn check<")[0]
    src = src[: src.index("fn pool<")] + src[src.index("fn handoff<") :]
    src = src.replace("use iot_pool::Bitmap;", "use tail::Tail;")
    if case == "E":
        src = once(src, "type Key = u16;", "type Key = tt_contracts::identity::Ticket;")
        src = once(
            src,
            "[1, 2]",
            "let mut d=tt_contracts::identity::Requests::<10>::new().unwrap(); let a=d.begin().unwrap(); assert!(d.cancel()); [a,d.begin().unwrap()]",
        )
    src = once(src, "B: Pool>()", "B: Pool,const N:usize>()")
    src = once(
        src,
        "let a = p.put(8)",
        "let extra = if N==3 {Some(p.put(7).unwrap())}else{None};let a = p.put(8)",
    )
    src = once(
        src,
        "assert_eq!(s.try_consume(2, Some), None);",
        "if let Some(x)=extra {assert_eq!(p.take(x),Some(7));}assert_eq!(s.try_consume(2, Some), None);",
    )
    return src + read(HERE / "extension.rs")


def build(case, bug="", miri=False):
    with tempfile.TemporaryDirectory(dir="target") as temp:
        w = Path(temp)
        dst = copy(w, case)
        for name in ("src", "components/pool"):
            shutil.copytree(
                name,
                w / name,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("target", "Cargo.lock"),
            )
        shutil.copyfile("Cargo.toml", w / "Cargo.toml")
        with (dst / "Cargo.toml").open("a") as f:
            f.write('\ntinkertoy-rs={path="../.."}\ntail={path="../tail"}\n')
        tail = w / "components/tail"
        (tail / "src").mkdir(parents=True)
        (tail / "Cargo.toml").write_text(
            '[package]\nname="tail"\nversion="0.1.0"\nedition="2021"\n[dependencies]\ntt-interfaces={path="../../src/interfaces"}\n'
        )
        shutil.copyfile(HERE / "tail.rs", tail / "src/lib.rs")
        (dst / "src/main.rs").write_text(generate(case))
        if bug:
            file, a, b = {
                "queue": (
                    "src/contracts/request.rs",
                    "self.0 = [self.0[1], None];",
                    "self.0 = [None,None];",
                ),
                "handoff": (
                    "components/tail/src/lib.rs",
                    "self.0.get_mut(index)?.take()",
                    "self.0.get_mut(index)?.take().map(|x| if x == 9 {8} else {x})",
                ),
                "pool": (
                    "components/tail/src/lib.rs",
                    "self.0.get_mut(index)?.take()",
                    "self.0.get_mut(index)?.take().map(|x| x ^ 1)",
                ),
                "commit": (
                    "components/control/src/lib.rs",
                    "let result = stage(sample)?;",
                    "lane.access = Access::Free; let result = stage(sample)?;",
                ),
                "channel": (
                    "src/contracts/transfer.rs",
                    "if self.home.is_none() || self.phase() == Phase::Waiting",
                    "if self.home.is_none()",
                ),
            }[bug]
            (w / file).write_text(once(read(w / file), a, b))
        if miri:
            text = sp.check_output(
                [
                    "cargo",
                    "+nightly-2025-02-01",
                    "miri",
                    "test",
                    "--offline",
                    "--bin",
                    "tt-control",
                    "--",
                    "--test-threads=1",
                ],
                cwd=dst,
                text=True,
            )
            assert "2 passed; 0 failed" in text
            (ROOT / "extension-miri.txt").write_text(text.strip() + "\n", newline="\n")
            return
        sp.run(
            ["cargo", "build", "--offline", "--release", "--quiet"], cwd=dst, check=True
        )
        exe = (
            dst
            / "target/release"
            / ("tt-control.exe" if sys.platform == "win32" else "tt-control")
        )
        shutil.copyfile(exe, BIN / (case + bug + exe.suffix))
        print(case, bug, "built", flush=True)


if __name__ == "__main__":
    assert __debug__
    if "miri" in sys.argv:
        build("E", miri=True)
    elif "handoff" in sys.argv:
        build("P", "handoff")
    else:
        for case in "PQTE":
            build(case)
        for bug in ("queue", "pool", "commit", "channel", "handoff"):
            build("P", bug)
