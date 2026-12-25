"""Run N10 compatibility jobs, keeping released snapshots immutable."""

import os, sys, runpy
from pathlib import Path

sys.path.insert(0, "tools/n10")
import external

assert __debug__
external.out = (
    Path(os.environ.get("TT_REPLAY_OUT", "results/open-assembly/n11")) / "n10"
)
external.out.mkdir(exist_ok=True, parents=True)
external.test()
runpy.run_path("tools/n10/boundary.py")
runpy.run_path("tools/n10/matched.py")
