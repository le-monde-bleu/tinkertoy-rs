import subprocess, shutil, sys
from pathlib import Path

target = "thumbv7m-none-eabi"
variant = "fmt" if "--fmt" in sys.argv else "rust"
out = Path("target", variant)
out.mkdir(exist_ok=True)
for name in ["gateway"] if variant == "fmt" else ["sensor", "actuator", "gateway"]:
    features = ["--features", "fmt-http"] if variant == "fmt" else []
    subprocess.run(
        [
            "cargo",
            "rustc",
            "--release",
            *features,
            "--target",
            target,
            "--example",
            name,
            "--",
            "-C",
            "link-arg=-Tboard.ld",
        ],
        check=True,
    )
    shutil.copyfile(
        Path("target", target, "release/examples", name),
        out / (("monitor" if name == "sensor" else name) + ".elf"),
    )
