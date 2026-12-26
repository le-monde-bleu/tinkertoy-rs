"""Repeat the two fixed-route stack increases with both exact archived ELFs."""

import json, sys, zipfile
from pathlib import Path as P

sys.path.insert(0, "tools/n12")
import observe as obs

assert __debug__
root = P(sys.argv[1]) / "results/open-assembly"
obs.out = root / "n19/repeats"
obs.out.mkdir(exist_ok=True)
records = {}
for tag, checkout in [("n18", P(sys.argv[2])), ("n19", P.cwd())]:
    with zipfile.ZipFile(root / tag / "regression.zip") as z:
        rows = json.loads(z.read("n14-replay/arm-fixed-images.json"))
    for mode in ("stats", "extra"):
        src = checkout / "target" / ("n12-arm-fixed-" + mode) / "monitor.elf"
        assert obs.sha(src) == rows[mode]["sha"]
        for i in range(3):
            key = f"{tag}-{mode}-{i}"
            v = obs.run("arm", key, src, mode == "stats", False)
            assert v["history"] == rows[mode]["history"]
            records[key] = v
            print(key, v["active"]["joint"], flush=True)
(obs.out / "records.json").write_text(
    json.dumps(records, sort_keys=True, indent=2) + "\n", newline="\n"
)
