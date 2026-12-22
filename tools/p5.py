"""Replay P4, then verify the independent P4 images and linked service selection."""

from pathlib import Path
import json
import subprocess as sp
import sys
import p1
import p3
import p4
from ia32_abi import check

BASE = "627ce259c1adf965e46047d9c3cea8cab6c7e174"
OUT = Path("results/architecture-p5")


def run(write):
    p4.run(False)
    old = p4.OUT / "after"
    if write:
        pinned = sp.check_output(
            ["git", "show", BASE + ":results/architecture-p4/images.json"]
        )
        assert json.loads(pinned) == json.loads((p4.OUT / "images.json").read_bytes())
        p1.capture(OUT, BASE, True)
    env, prev = [
        json.loads((folder / "environment.json").read_bytes())
        for folder in (OUT, p4.OUT)
    ]
    for field in ("rustc", "cargo"):
        assert env[field] == prev[field], field
    p1.compare(write, OUT, BASE, old, ("p4_B", "p5_B"))
    check(OUT / "after/ia32")
    p3.acceptance(write, OUT, "P5", p3.OUT / "acceptance/ports")
    p4.symbols(write, OUT, "P5")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
