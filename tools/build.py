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
    extra = []
    if variant == "probes":
        flag = "print-probe"
        lib = Path("target/ref/TinkerLibrary/TinkerLibrary")
        gcc = next(
            Path("target").glob("xpack-arm-*/bin/arm-none-eabi-gcc.exe"),
            "arm-none-eabi-gcc",
        )
        for source in [lib / "Print.c", Path("tools/print_probe.c")]:
            obj = out / (source.stem + ".o")
            subprocess.run(
                [
                    gcc,
                    "-Os",
                    "-mthumb",
                    "-mcpu=cortex-m3",
                    "-ffreestanding",
                    "-ffunction-sections",
                    "-I",
                    lib,
                    "-c",
                    source,
                    "-o",
                    obj,
                ],
                check=True,
            )
            extra.extend(["-C", f"link-arg={obj}"])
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
            "link-arg=-Tboards/lm3s811/link.ld",
            *extra,
        ],
        check=True,
    )
    shutil.copyfile(
        Path("target", target, "release/examples", name),
        out / (("monitor" if name == "sensor" else name) + ".elf"),
    )
