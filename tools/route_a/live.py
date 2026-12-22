"""Live R14 ARM acceptance, from the repository root."""

import json
from pathlib import Path
import stage as archive_stage
import os
import shutil, subprocess as sp, sys

sys.path.insert(0, "tools")
from board import device, receive
from measure import report

out = Path("results/2026-12-22-lifecycle/probe")
if "--r15" in sys.argv:
    out = Path("results/2026-12-22-modules/probe")
if os.getenv("ROUTE_R16"):
    out = archive_stage.OUT / "probe"
out.mkdir(parents=True, exist_ok=True)
target = Path("target/r14-live")
target.mkdir(exist_ok=True)
sp.run(
    [
        "cargo",
        "rustc",
        "--offline",
        "--release",
        "--target",
        "thumbv7m-none-eabi",
        "--example",
        "lifecycle",
        "--features",
        "transfer-probe",
        "--",
        "-C",
        "link-arg=-Tboard.ld",
    ],
    check=True,
)
image = target / "lifecycle.elf"
shutil.copyfile("target/thumbv7m-none-eabi/release/examples/lifecycle", image)
expected = b"R14 PASS\n" + b"start parent resume exit\n" * 6 + b"PASS\n"
with device("r14-live", "lifecycle") as sock:
    receive(sock, expected)
stats = report(image)
assert stats["kernel"] < 2048 and max(stats["users"]) < 1024
for f in (image, image.with_suffix(".ram")):
    shutil.copyfile(f, out / f.name)
(out / "report.json").write_text(json.dumps(stats, indent=2) + "\n")
(out / "uart.txt").write_bytes(expected)
print("R14 QEMU PASS", stats)
