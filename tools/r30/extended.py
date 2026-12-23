"""R30: reuse R28 test drivers without writing any historical archive."""

import sys
from pathlib import Path

sys.path.insert(0, "tools/r28")
import variants

root = Path("results/paper/r30")
root.mkdir(exist_ok=True, parents=True)
variants.ROOT = root
import importlib.util

spec = importlib.util.spec_from_file_location("capture28", "tools/r28/run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

run.BASE = run.run26.PREV = root.parent / "r28"
if __name__ == "__main__":
    assert __debug__
    for group in sys.argv[1:] or ["clients", "features", "extensions", "host"]:
        print("START", group, flush=True)
        if group in ("clients", "features", "extensions"):
            sys.argv = [__file__, "--" + group]
            run.run26.main()
        elif group == "host":
            run.host()
        elif group == "images":
            run.images()
        elif group == "time":
            run.boots("time")
        else:
            raise ValueError(group)
        print("PASS", group, flush=True)
