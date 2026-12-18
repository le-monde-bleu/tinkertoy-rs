"""Paired clean ARM builds in isolated source and output directories."""

from pathlib import Path
import io, json, os, platform, subprocess as sp, tarfile, tempfile, time
import psutil

OUT = Path("results/2026-12-19-cost")
REVS = {
    "R0": "9dd8b9dcccd0cad04a28a85f6ff10c52e7159ea3",
    "R9": "3abd38a3b7487e1a3522cc991fa740f4da0c43f1",
}


def build():
    OUT.mkdir(exist_ok=True)
    Path("target").mkdir(exist_ok=True)
    cmd = [
        "cargo",
        "rustc",
        "--offline",
        "--locked",
        "--release",
        "--target",
        "thumbv7m-none-eabi",
        "--example",
    ]
    results = dict(
        cpu=platform.processor(),
        os=platform.platform(),
        rust=sp.check_output(["rustc", "-vV"], text=True),
        revs=REVS,
        rows=[],
    )
    with tempfile.TemporaryDirectory(dir="target") as d:
        for stage, rev in REVS.items():
            raw = sp.check_output(
                [
                    "git",
                    "archive",
                    rev,
                    "src",
                    "examples",
                    "board.ld",
                    "Cargo.toml",
                    "Cargo.lock",
                ]
            )
            with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                t.extractall(Path(d) / stage, filter="data")
        for i in range(7):
            for role in ["gateway", "lifecycle"]:
                for stage in ["R0", "R9"] if i % 2 else ["R9", "R0"]:
                    with tempfile.TemporaryDirectory(dir=d) as target:
                        args = cmd + [role, "--", "-C", "link-arg=-Tboard.ld"]
                        start = time.perf_counter()
                        p = sp.Popen(
                            args,
                            cwd=Path(d) / stage,
                            env=dict(
                                os.environ,
                                CARGO_TARGET_DIR=str(Path(target).resolve()),
                                CARGO_INCREMENTAL="0",
                            ),
                        )
                        parent = psutil.Process(p.pid)
                        peaks = {}
                        while p.poll() is None:
                            try:
                                for child in parent.children(recursive=True):
                                    try:
                                        if child.name().lower() in (
                                            "rustc.exe",
                                            "rustc",
                                        ):
                                            m = child.memory_info()
                                            peaks[child.pid] = max(
                                                peaks.get(child.pid, 0),
                                                getattr(m, "peak_wset", m.rss),
                                            )
                                    except psutil.NoSuchProcess:
                                        pass
                            except psutil.NoSuchProcess:
                                pass
                            time.sleep(0.01)
                        wall = time.perf_counter() - start
                        assert p.returncode == 0 and peaks
                        row = dict(
                            pair=i,
                            role=role,
                            stage=stage,
                            wall_ms=round(wall * 1000, 2),
                            rustc_peak=max(peaks.values()),
                        )
                        print(row, flush=True)
                        results["rows"].append(row)
                        (OUT / "build.json").write_text(
                            json.dumps(results, indent=2) + "\n"
                        )


if __name__ == "__main__":
    build()
