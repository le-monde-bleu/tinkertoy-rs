"""P22 portable regression and independent Miri run in the frozen comparison checkout."""

import json, sys, re, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

w = P(sys.argv[1]).resolve()
expected = r.read(P("experiments/p22/results/host.json"))
for mode, args in (("host", []), ("miri", ["+nightly-2025-02-01", "miri"])):
    data = sp.check_output(
        [
            "cargo",
            *args,
            "test",
            "--frozen",
            "--workspace",
            "--features",
            "tt-composition/machine",
            "--lib",
            "--tests",
            "--",
            "--test-threads=1",
            "--nocapture",
            *(["--skip", "bounded_full"] if args else []),
        ],
        cwd=w,
        env=dict(r.env, CARGO_TARGET_DIR=str(w / "checks")),
        text=True,
        encoding="utf8",
    )
    cases = sorted(re.findall(r"^test (\S+) \.\.\.", data, re.M))
    print(mode, len(cases), flush=True)
    if args:
        expected.remove("bounded_full")
    assert cases == expected, (mode, set(expected) - set(cases))
    (w / "out" / (mode + ".txt")).write_text(data, encoding="utf8", newline="\n")
