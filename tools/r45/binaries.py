"""Run R44 image drivers in a disposable checkout with the reviewed source path."""

from pathlib import Path
import sys, runpy, subprocess

root = Path(__file__).resolve().parents[2]
work = Path.cwd()
if root == work or not __debug__:
    raise RuntimeError("requires separate replay checkout and enabled assertions")
base = "a5240ab563e0588f8b96c1c0efcb0948c80279d5"
if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != base:
    raise RuntimeError("wrong replay revision")
for path in (root / "src/foundation").glob("*"):
    if path.is_file():
        assert path.read_bytes().replace(b"\r\n", b"\n") == (
            work / path.relative_to(root)
        ).read_bytes().replace(b"\r\n", b"\n")
steps = "loaded clients policy prologue guards selector_cost pio".split()
if len(sys.argv) == 1:
    for step in steps:
        subprocess.run([sys.executable, "-B", __file__, step], check=True)
        print(step, "PASS", flush=True)
else:
    step = sys.argv[1]
    assert step in steps
    sys.path[:0] = ["tools/r44", "tools/r38", "target/r44/.emu"]
    import scenario_image, image

    # Reuse the canonical foundation library only. Outputs and emulators
    # remain in the isolated tree. loaded.py already remaps its R43 control.
    scenario_image.ROOT = root
    scenario_image.LIB = image.LIB = root / "src/foundation"
    runpy.run_path("tools/r44/" + step + ".py", run_name="__main__")
