"""Replay R31's full oracle for each real provider pair, without timing selection."""

import sys, tempfile, subprocess as sp
from pathlib import Path

sys.path.insert(0, "tools/r31")
from bench import build
from model31 import ALL, MANUAL, inputs, select

assert __debug__
records = ["case,providers,unit,checks,revalidate"]
for case in "QTEP":
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        exe = build(Path(tmp), case)
        jobs = [(k, u) for k in ["00", *MANUAL] for u in ALL]
        commands = "".join(f"{k} {u}\n" for k, u in jobs)
        lines = sp.check_output([exe], input=commands, text=True).splitlines()
        for (k, u), line in zip(jobs, lines, strict=True):
            key, n, _ = line.split()
            assert key == k
            planned = select(inputs(case, "00"), inputs(case, k))
            assert planned == MANUAL.get(k, [])
            records.append(f"{case},{k},{u},{n},{int(u in planned)}")
        print(case, "PASS", flush=True)
Path("results/paper/r33/control.csv").write_text(
    "\n".join(records) + "\n", newline="\n"
)
