"""Repeat the same binaries; never replace the initial observation."""

import json, sys
from pathlib import Path as P

sys.path.insert(0, "tools/n12")
import observe as obs

out = obs.out = P("results/open-assembly/n21/review")
repeats = {}
for mode in ("full", "auto", "held,stats"):
    key = "n13-held-stats" if mode == "held,stats" else "n14-run-" + mode
    src = P(f"target/n12-arm-{key}/monitor.elf")
    repeats[mode] = [
        obs.run("arm", f"n14-repeat-{key}-{i}", src, mode == "held,stats", True)
        for i in range(3)
    ]
(out / "stack.json").write_text(json.dumps(repeats, indent=2) + "\n", newline="\n")
