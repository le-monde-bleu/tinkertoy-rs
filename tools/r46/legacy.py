"""Rebuild legacy approved clients using only clean inputs, with a stable diagnostic path."""

from pathlib import Path
import sys, subprocess, runpy

REV = "fdcf981a5307f54e2ea4acda8e9423236eba218b"
# This is a virtual destination for rustc path remapping. No reads from this directory.
ORIGINAL = str(Path(__file__).resolve().parents[2] / "src/foundation")
STEPS = "loaded clients policy prologue guards selector_cost pio".split()


def invoke():
    if (
        not __debug__
        or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        != REV
    ):
        raise RuntimeError("expected clean R45 replay checkout")
    if len(sys.argv) == 1:
        for step in STEPS:
            subprocess.run([sys.executable, "-B", __file__, step], check=True)
            print(step, "PASS", flush=True)
        return
    step = sys.argv[1]
    assert step in STEPS
    sys.path[:0] = ["tools/r44", "tools/r38", "target/r44/.emu"]
    run = subprocess.run

    def mapped(args, *a, **kw):
        if (
            isinstance(args, list)
            and args[0] == "rustc"
            and "--crate-name=tt_foundation" in args
        ):
            source = next(Path(v).parent for v in args if str(v).endswith("lib.rs"))
            args = [v for v in args if not str(v).startswith("--remap-path-prefix=")]
            args.append(f"--remap-path-prefix={source}={ORIGINAL}")
        return run(args, *a, **kw)

    subprocess.run = mapped
    try:
        runpy.run_path("tools/r44/" + step + ".py", run_name="__main__")
    finally:
        subprocess.run = run


if __name__ == "__main__":
    invoke()
