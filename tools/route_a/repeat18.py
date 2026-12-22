"""Repeat SDK Gateway builds in independent clean directories."""

import os, subprocess as sp, tempfile, sys, json
from pathlib import Path
from develop17 import export, OUT, table
from board17 import run


def main():
    assert os.getenv("ROUTE_R18")
    rows = []
    for i in range(3):
        root = Path("target") / f"repeat18-{i}"
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            base = Path(tmp).resolve()
            fw = base / "framework"
            assert export(fw) == json.loads((OUT / "source.json").read_bytes())
            app = base / "app-gateway"
            for args in [
                ["new", "gateway", app],
                ["build", app, "-o", (root / "gateway.elf").resolve()],
            ]:
                sp.run(
                    [sys.executable, fw / "sdk/compose.py", *args],
                    cwd=base,
                    env=dict(os.environ, PYTHONUTF8="1"),
                    check=True,
                )
            rows.append(run("gateway", root))
    table("repeat18.csv", "build,task,flash,static_ram,msp,users,sha256", rows)


if __name__ == "__main__":
    main()
