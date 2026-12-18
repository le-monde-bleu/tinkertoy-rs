"""Run from the repository root. Keep the previous archived results untouched."""

import csv
import json
import shutil
import subprocess as sp
import sys
from pathlib import Path
from measure import layout

corrected = "--corrected" in sys.argv
baseline = "cpp-uart-idle" if corrected else "cpp"
out = Path("target/results-corrected" if corrected else "target/results")
out.mkdir(exist_ok=True, parents=True)


def run(*args, limit=240):
    print(" ".join(args), flush=True)
    sp.run(args, check=True, timeout=limit)


def script(name, *args):
    run(sys.executable, "tools/" + name + ".py", *args)


if "--built" not in sys.argv:
    if "--offline" not in sys.argv:
        script("reference")
    script("cpp", *(["--uart", "--resume-idle"] if corrected else []))
    script("cpp", "--eval")
    run("cargo", "fmt", "--check")
    run("cargo", "test")
    run("cargo", "test", "--features", "fmt-http")
    run("cargo", "clippy", "--all-targets", "--", "-D", "warnings")
    run(
        "cargo",
        "clippy",
        "--target",
        "thumbv7m-none-eabi",
        "--example",
        "lifecycle",
        "--example",
        "sensor",
        "--example",
        "actuator",
        "--example",
        "gateway",
        "--",
        "-D",
        "warnings",
    )
    script("build")
    script("build", "--fmt")

script("lines")
script("buddy")
script("regression")
for version in (baseline, "rust", "fmt"):
    script("board", version, "1000", *(["gateway"] if version == "fmt" else []))
summary = sp.check_output(
    [sys.executable, "tools/measure.py", *(["--corrected"] if corrected else [])]
)
data = json.loads(summary)
with (out / "rtt.csv").open("w", newline="") as f:
    rows = csv.writer(f)
    rows.writerow(["sample", "cpp_ms", "rust_ms", "fmt_ms"])
    columns = [json.loads(Path("target", v, "times.json").read_text()) for v in data]
    for i, samples in enumerate(zip(*columns, strict=True), 1):
        rows.writerow([i, *samples])
for version, values in data.items():
    assert values["time_ms"]["n"] == 1000
    for role, metrics in values.items():
        if role == "time_ms":
            continue
        assert 0 < metrics["flash"] <= 65536
        assert all(0 < x < 1024 for x in metrics["users"])
        assert 0 < metrics["kernel"] < (1024 if version == baseline else 2048)
        for ext in ("ram", "regs"):
            shutil.copyfile(
                Path("target", version, role + "." + ext),
                out / (version + "-" + role + "." + ext),
            )
evaluation = {
    role: layout(Path("target/eval", role + ".elf"))[:2]
    for role in ("monitor", "actuator", "gateway")
}
(out / "eval_flash_ram.json").write_text(json.dumps(evaluation, indent=2))
(out / "summary.json").write_bytes(summary)
print("PASS -", out.as_posix())
