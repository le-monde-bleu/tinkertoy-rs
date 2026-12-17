import subprocess, shutil, sys
from pathlib import Path

target = "thumbv7m-none-eabi"
variant = next(
    (key for key in ("fmt", "probes", "stack-exp") if "--" + key in sys.argv), "rust"
)
out = Path("target", variant)
out.mkdir(exist_ok=True)
targets = {"fmt": ["gateway"], "probes": ["lifecycle"]}.get(
    variant, ["sensor", "actuator", "gateway"]
)
for name in targets:
    flag = {"fmt": "fmt-http", "stack-exp": "stack-exp"}.get(variant)
    features = ["--features", flag] if flag else []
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
