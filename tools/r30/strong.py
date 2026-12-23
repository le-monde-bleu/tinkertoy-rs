"""Run Q (central), T (manual typestate) and E (channel) against identical inputs."""

import csv
import json
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

from extended import root, run

b = run.b
m = run.measure26
m.WORK = Path("target/strong30")
m.OUT = root / "strong"


def setup(dst, case):
    if case == "T":
        shutil.copyfile("tools/r30/typed.rs", dst / "src/lib.rs")
    else:
        b.prepare(dst, case, "host")


def host():
    lines = ["case,queue,words,digest,exhaustion"]
    expected = (root / "behavior.csv").read_text().splitlines()
    for case in "QTE":
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            dst = Path(tmp) / "components/control"
            for d in ("components/control", "src/contracts"):
                shutil.copytree(
                    d, Path(tmp) / d, ignore=shutil.ignore_patterns("target")
                )
            setup(dst, case)
            src = (b.SRC / "test.rs").read_text()
            if case != "E":
                src = src.replace("identity::Ticket, ", "").replace(
                    "Ring<Ticket>", "Ring<u16>"
                )
            for q in ("Ring", "Shift"):
                (dst / "src/main.rs").write_text(src.replace("Ring", q))
                data = (
                    sp.check_output(["cargo", "run", "--release", "--offline"], cwd=dst)
                    .decode()
                    .strip()
                )
                assert "E," + data in expected, (case, q, data)
                lines.append(f"{case},{q},{data}")
    (root / "strong.csv").write_text("\n".join(lines) + "\n", newline="\n")


def build(case, arch):
    dest = m.OUT / arch / case
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        fw = Path(tmp) / "fw"
        for d in ("src", "platforms", "sdk", "components/control", "apps/edge"):
            shutil.copytree(
                d, fw / d, ignore=shutil.ignore_patterns("target", "__pycache__")
            )
        for f in ("board.ld", "Cargo.toml", "Cargo.lock"):
            shutil.copyfile(f, fw / f)
        setup(fw / "components/control", case)
        if case != "E":
            entry = fw / "platforms/shared/edge.rs"
            src = entry.read_text(encoding="utf8")
            for old, new in [
                ("Queue<tinkertoy_rs::identity::Ticket>", "Queue<u16>"),
                ("::pair(", "::new("),
            ]:
                assert src.count(old) == (2 if old.startswith("Queue") else 1), old
                src = src.replace(old, new)
            entry.write_text(src, encoding="utf8")
        app = Path(tmp) / "app"
        cli = [sys.executable, fw / "sdk/compose.py"]
        sp.run(cli + ["new", "edge", app], check=True)
        shutil.rmtree(fw / "apps")
        sp.run(
            cli + ["build", app, "--platform", arch, "-o", dest / "monitor.elf"],
            check=True,
        )
        shutil.copyfile(app / "system.toml", dest / "system.toml")


def boots():
    for arch in ("arm", "ia32"):
        for i, order in enumerate(("QTE", "TEQ", "EQT")):
            for case in order:
                m.sample(arch, case, i, "time")


if __name__ == "__main__":
    assert __debug__
    if "host" in sys.argv:
        host()
    if "build" in sys.argv:
        for arch in ("arm", "ia32"):
            for case in "QTE":
                build(case, arch)
    if "trace" in sys.argv:
        if not m.DLL.exists():
            m.build()
        for arch in ("arm", "ia32"):
            for i, order in enumerate(("QTE", "TEQ", "EQT")):
                for case in order:
                    m.sample(arch, case, i, "trace")
    if "boots" in sys.argv:
        boots()
