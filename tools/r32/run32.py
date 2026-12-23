"""Build controls through the frozen R30 adapter, redirecting outputs to R32."""

import sys
import shutil
import tempfile
import subprocess as sp
from pathlib import Path

sys.path.insert(0, "tools/r30")
import strong as s
from extended import run
import miri

ROOT = Path("results/paper/r32")
ROOT.mkdir(exist_ok=True, parents=True)
run.ROOT = run.run26.ROOT = run.b.ROOT = run.test26.ROOT = s.root = ROOT
run.BASE = run.run26.PREV = ROOT.parent / "r31"
run.run26.REG = ROOT / "regression"
s.m.WORK = Path("target/strong32")
s.m.OUT = ROOT / "strong"
miri.out = ROOT / "miri"
prepare = s.setup


def setup(dst, case):
    if case == "P":
        shutil.copyfile("tools/r31/prototype.rs", dst / "src/lib.rs")
    else:
        prepare(dst, case)


s.setup = setup


def copy(dst, case):
    for d in ("components/control", "src/contracts"):
        shutil.copytree(
            d, dst / d, ignore=shutil.ignore_patterns("target", "Cargo.lock")
        )
    control = dst / "components/control"
    setup(control, case)
    return control


def checks():
    miri.out.mkdir(exist_ok=True)
    (miri.out / "version.txt").write_bytes(
        sp.check_output(miri.cmd[:3] + ["--version"])
    )
    if "--import" in sys.argv:
        assert Path("target/miri32.exit").read_text().strip() == "0"
        text = Path("target/miri32.log").read_text(encoding="utf8")
    else:
        text = miri.run(
            ["--locked"]
            + [
                t
                for n in ["identity", "transfer", "model21", "modules", "resource30"]
                for t in ("--test", n)
            ]
        )
    # Keep test records, omit absolute Cargo cache paths from build warnings.
    text = text[text.index("running ") :]
    miri.capture("suites", text, 19)
    if "--import" not in sys.argv:
        pairs()


def pairs():
    miri.out.mkdir(exist_ok=True)
    for case in "QTEP":
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            dst = copy(Path(tmp), case)
            test = Path("tools/r30/pairs.rs").read_text()
            if case == "E":
                test = test.replace(
                    "type Key = u16;", "type Key = tt_contracts::identity::Ticket;"
                )
            (dst / "tests").mkdir(exist_ok=True)
            (dst / "tests/pairs.rs").write_text(test)
            miri.capture(case, miri.run(["--test", "pairs"], dst), 2)


if __name__ == "__main__":
    assert __debug__
    for group in list(sys.argv[1:]):
        print("START", group, flush=True)
        if group in ("clients", "features", "extensions"):
            sys.argv = [__file__, "--" + group]
            run.run26.main()
        elif group == "host":
            run.host()
        elif group == "build":
            for arch in ("arm", "ia32"):
                for case in "QTEP":
                    s.build(case, arch)
        elif group in ("time", "trace"):
            if group == "trace" and not s.m.DLL.exists():
                s.m.build()
            for arch in ("arm", "ia32"):
                for i, order in enumerate(("QTEP", "PEQT", "TPQE")):
                    for case in order:
                        s.m.sample(arch, case, i, group)
        elif group == "cases":
            for mode, cmd in [("host", ["cargo", "test"]), ("miri", miri.cmd)]:
                opts = ["--offline"] if mode == "host" else []
                output = sp.check_output(
                    cmd
                    + opts
                    + [
                        "--locked",
                        "--manifest-path",
                        "tools/r32/Cargo.toml",
                        "--target-dir",
                        "target/evidence32",
                        "--",
                        "--test-threads=1",
                    ],
                    text=True,
                )
                assert "8 passed; 0 failed; 0 ignored" in output
                (ROOT / "cases").mkdir(exist_ok=True)
                (ROOT / "cases" / (mode + ".txt")).write_text(
                    output.strip() + "\n", newline="\n"
                )
        elif group == "pairs":
            pairs()
        elif group == "miri":
            checks()
        elif group != "--import":
            raise ValueError(group)
        print("PASS", group, flush=True)
