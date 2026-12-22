"""Replay P5, then verify the independent P4 images and linked service selection."""

from pathlib import Path
import json
import subprocess as sp
import sys
import p1
import p3
import p4
import p5
from ia32_abi import check

BASE = "73b12348b80e199af90c89808b87fd7fec8ddf80"
OUT = Path("results/architecture-p6")


def run(write):
    p5.run(False)
    old = p5.OUT / "after"
    if write:
        pinned = sp.check_output(
            ["git", "show", BASE + ":results/architecture-p5/images.json"]
        )
        assert json.loads(pinned) == json.loads((p5.OUT / "images.json").read_bytes())
        p1.capture(OUT, BASE, True)
    env, prev = [
        json.loads((folder / "environment.json").read_bytes())
        for folder in (OUT, p5.OUT)
    ]
    for field in ("rustc", "cargo"):
        assert env[field] == prev[field], field
    p1.compare(write, OUT, BASE, old, ("p5_B", "p6_B"))
    check(OUT / "after/ia32")
    p3.acceptance(write, OUT, "P6", p3.OUT / "acceptance/ports")
    p4.symbols(write, OUT, "P6")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
