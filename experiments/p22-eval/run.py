"""From the project root. Use a new output path so previous runs remain intact."""

import os, sys, subprocess as sp, tempfile, shutil
from pathlib import Path as P

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit("python -B experiments/p22-eval/run.py NEW_RESULTS")
dest = P(sys.argv[1]).resolve()
if dest.exists():
    raise FileExistsError(dest)
env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")


def call(script, *args):
    sp.run(
        [sys.executable, "-B", "experiments/" + script + ".py", *args],
        check=True,
        env=env,
    )


with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt-eval22-") as tmp:
    w = P(tmp)
    call("p22-eval/build", w, "stage", "ports", "cpp", "rust")
    call("compare/source", w)
    call("p22-eval/boundary", w)
    call("p22-eval/tests", w)
    call("compare/loop", w, "cpp", "rust", "word", "freertos", "zephyr")
    for extra in [[], ["trial2"], ["trial3"]]:
        call("compare/measurements", w, "trace", "freertos", "zephyr", *extra)
    call("compare/layout", w)
    call("compare/measurements", w, "rtt", "guest")
    call("p22-eval/archive", w)
    call("p22-eval/audit", w / "out")
    call("p22-eval/plot", w / "out")
    shutil.copytree(w / "out", dest)
