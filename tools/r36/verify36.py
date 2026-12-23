"""Read-only by default. Run from the repository root on the matching revision."""

from pathlib import Path
import sys, json
import analyze
from rebuild import ROOT, OUT, HERE, dump


def snapshot(record):
    inventory = {}
    for base in (HERE, OUT):
        for f in base.rglob("*"):
            if not f.is_file() or f == OUT / "sha256.json" or "__pycache__" in f.parts:
                continue
            inventory[f.relative_to(ROOT).as_posix()] = analyze.digest(f)
    if record:
        dump("sha256.json", inventory)
    old = json.loads((OUT / "sha256.json").read_bytes())
    assert old == inventory, [
        k for k in old.keys() | inventory.keys() if old.get(k) != inventory.get(k)
    ][:4]
    print("R36 snapshot PASS", len(inventory))


if __name__ == "__main__":
    assert __debug__ and set(sys.argv[1:]) <= {"--record", "--no-render"}
    record = "--record" in sys.argv
    assert not (record and "--no-render" in sys.argv)
    analyze.main()
    if "--no-render" not in sys.argv:
        from plots import render

        render(record)
    snapshot(record)
