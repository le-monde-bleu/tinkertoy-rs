"""Read-only R25 verification. --all recaptures the experiment; --record indexes grouped runs."""

import csv, io, json, sys, subprocess as sp
from pathlib import Path
import run23, run24, clients24, edge24
from compare23 import measure, read

ROOT = Path("results/paper/r25")
PREV = ROOT.parent / "r24"
REG = ROOT / "regression"


def launch(name, *opts):
    sp.run([sys.executable, "tools/" + name + ".py", *opts], check=True)


def edge(check):
    edge24.OUT = ROOT / "edge"
    edge24.CHECK = check
    edge24.main()


def compare(record):
    run24.ROOT, run24.PREV, run24.REG = ROOT, PREV, REG
    run24.RECORD = record
    run24.compare()
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(
        ["arch", "clients", "scheduler"]
        + [
            k + "_" + v
            for k in ("file", "static_or_loaded", "msp", "task")
            for v in ("r24", "r25", "delta")
        ]
    )
    for arch in edge24.ARCHES:
        for clients in (1, 2):
            for mode in ("cooperative", "preempt"):
                path = Path("edge", arch, f"{clients}-{mode}")
                a, b = PREV / path, ROOT / path
                assert (a / "system.toml").read_text() == (
                    b / "system.toml"
                ).read_text()
                row = [arch, clients, mode]
                for old, new in zip(
                    measure(a / "monitor.elf", arch),
                    measure(b / "monitor.elf", arch),
                    strict=True,
                ):
                    row.extend([old, new, new - old if old != "" else ""])
                w.writerow(row)
    run24.archive(ROOT / "edge-delta.csv", s.getvalue())


def main():
    if not __debug__ or sys.argv[1:] not in ([], ["--record"], ["--edge"], ["--all"]):
        sys.exit("python tools/paper/run25.py [--edge | --record | --all]")
    if "--edge" in sys.argv:
        return edge(False)
    record = len(sys.argv) > 1
    if "--all" in sys.argv:
        for opts in [("--uart",), ("--uart", "--resume-idle"), ("--eval",)]:
            launch("cpp", *opts)
        launch("route_a/regress15", "--r25")
        for mode in ["--all-features", "--no-default-features"]:
            sp.run(["cargo", "test", "--offline", "--locked", mode], check=True)
        clients24.ROOT = ROOT
        clients24.OUT = ROOT / "downstream"
        clients24.main()
        launch("paper/probes25")
        edge(False)
        launch("paper/matrix25")
        launch("paper/control25")
        launch("paper/size25")
    files = list(REG.glob("*-run.csv"))
    assert (
        len(files) == 18 and [r["exit"] for f in files for r in read(f)] == ["0"] * 59
    )
    assert (
        REG / "baseline.txt"
    ).read_text().strip() == "0e76bee80ff2e419a80061b197f55780bde128d4"
    assert "3 passed" in (ROOT / "sessions.txt").read_text()
    assert json.loads((ROOT / "downstream/isolation.json").read_bytes()) == json.loads(
        (PREV / "downstream/isolation.json").read_bytes()
    )
    edge(True)
    launch("paper/matrix25", "--check")
    launch("paper/control25", "--check")
    launch("paper/size25", "--check")
    assert len(read(ROOT / "probes.csv")) == 12
    compare(record)
    run23.ROOT = ROOT
    run23.DIGEST = ROOT / "sha256.json"
    data = run23.manifest()
    run24.archive(run23.DIGEST, json.dumps(data, sort_keys=True, indent=2) + "\n")
    print("R25 PASS", len(data), "files, 59 commands, 20 replacement images")


if __name__ == "__main__":
    main()
