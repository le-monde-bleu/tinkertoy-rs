"""Replay R23 clients on current sources without touching the frozen archive."""

import json, shutil, subprocess as sp, tempfile
from pathlib import Path
import audit23, downstream23

ROOT = Path("results/paper/r24")
OUT = ROOT / "downstream"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audit23.OUT = downstream23.OUT = OUT
    with tempfile.TemporaryDirectory(dir="target") as d:
        work = Path(d).resolve()
        for name in ("src/contracts", "components/control"):
            shutil.copytree(
                name, work / name, ignore=shutil.ignore_patterns("target", "Cargo.lock")
            )
        tests = work / "components/control/tests"
        tests.mkdir()
        shutil.copyfile("tools/paper/sessions24.rs", tests / "sessions.rs")
        result = sp.check_output(
            ["cargo", "test", "--offline", "--test", "sessions"], cwd=tests.parent
        )
        assert b"3 passed" in result
        (ROOT / "sessions.txt").write_bytes(result)
    with tempfile.TemporaryDirectory(dir="target") as d:
        data = audit23.main(Path(d).resolve())
        (OUT / "isolation.json").write_text(
            json.dumps(data, indent=2) + "\n", newline="\n"
        )
    with tempfile.TemporaryDirectory(dir="target") as d:
        downstream23.images(Path(d).resolve())


if __name__ == "__main__":
    main()
