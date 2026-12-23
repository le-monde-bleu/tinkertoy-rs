"""Offline host oracle in an isolated Cargo consumer."""

import subprocess as sp, tempfile, sys
from pathlib import Path

ROOT = Path("results/paper/r25")


def main():
    with tempfile.TemporaryDirectory(dir="target") as d:
        t = Path(d).resolve()
        (t / "src").mkdir()
        (t / "src/main.rs").write_bytes(Path("tools/paper/probes25.rs").read_bytes())
        sp.run(
            [sys.executable, "sdk/compose.py", "new", "pool", t / "bitmap"], check=True
        )
        (t / "bitmap/src/lib.rs").write_bytes(
            Path("sdk/extensions/bitmap.rs").read_bytes()
        )
        (t / "Cargo.toml").write_text(
            f"""[package]
name="r25"
version="0.1.0"
edition="2021"
[dependencies]
tinkertoy-rs={{path="{Path.cwd().as_posix()}",features=["contracts"]}}
bitmap={{path="bitmap"}}
""",
            encoding="utf8",
        )
        data = sp.check_output(["cargo", "run", "--offline", "--release"], cwd=t)
        print(data.decode())
        ROOT.mkdir(parents=True, exist_ok=True)
        p = ROOT / "probes.csv"
        if "--check" not in sys.argv:
            p.write_bytes(data)
        assert p.read_text() == data.decode()


if __name__ == "__main__":
    main()
