"""Build the paper-inspired comparison images with the same Rust application."""

import os, shutil, sys, subprocess as sp
from pathlib import Path

root = Path("target/rtos")
gcc = next(Path("target").glob("xpack-arm-*/bin/arm-none-eabi-gcc.exe"))


def run(*cmd):
    sp.run(cmd, check=True)


flags = [
    "rustc",
    "--target",
    "thumbv7m-none-eabi",
    "--edition=2021",
    "-Cpanic=abort",
    "-Copt-level=s",
    "-Ccodegen-units=1",
]
lib = root / "libtinkertoy_rs.rlib"
run(*flags, "--crate-type=rlib", "--crate-name=tinkertoy_rs", "src/lib.rs", "-o", lib)


def free(archive, image):
    base = root / "freertos"
    port = base / "portable/GCC/ARM_CM3"
    run(
        gcc,
        "-mcpu=cortex-m3",
        "-mthumb",
        "-Os",
        "-ffreestanding",
        "-fdata-sections",
        "-ffunction-sections",
        "-Irtos",
        "-I",
        base / "include",
        "-I",
        port,
        "-nostartfiles",
        "--specs=nosys.specs",
        "-Wl,--gc-sections",
        "-Trtos/free.ld",
        "rtos/free.c",
        base / "tasks.c",
        base / "list.c",
        base / "event_groups.c",
        port / "port.c",
        archive,
        "-o",
        image,
    )


def zephyr(archive, image):
    py = (root / "python").absolute()
    source = next(root.glob("zephyr-6*")).absolute()
    cmsis = root / "cmsis"
    if not cmsis.exists():
        shutil.copytree(next(root.glob("cmsis-b*")), cmsis)
    os.environ.update(
        PYTHONPATH=str(py),
        PYTHONUTF8="1",
        ZEPHYR_BASE=source.as_posix(),
        GNUARMEMB_TOOLCHAIN_PATH=gcc.absolute().parents[1].as_posix(),
        ZEPHYR_TOOLCHAIN_VARIANT="gnuarmemb",
        PATH=str(py / "ninja/data/bin") + os.pathsep + os.environ["PATH"],
    )
    cmake = py / "cmake/data/bin/cmake.exe"
    build = root / ("z-" + image.stem)
    if not (build / "build.ninja").exists():
        run(
            cmake,
            "-GNinja",
            "-S",
            "rtos",
            "-B",
            build,
            "-DBOARD=qemu_cortex_m3",
            "-DZEPHYR_MODULES=" + cmsis.absolute().as_posix(),
            "-DRUST_APP=" + archive.absolute().as_posix(),
            "-DPYTHON_EXECUTABLE=" + Path(sys.executable).as_posix(),
        )
    run(cmake, "--build", build, "-j6")
    shutil.copyfile(build / "zephyr/zephyr.elf", image)


for role in ["monitor", "actuator", "gateway"]:
    archive = root / ("lib" + role + ".a")
    run(
        *flags,
        "--crate-type=staticlib",
        "--cfg",
        role,
        "--extern",
        "tinkertoy_rs=" + str(lib),
        "rtos/tasks.rs",
        "-o",
        archive
    )
    for system, builder in [("freertos", free), ("zephyr", zephyr)]:
        if sys.argv[1:] and system not in sys.argv[1:]:
            continue
        dest = Path("target") / system
        dest.mkdir(exist_ok=True)
        builder(archive, dest / (role + ".elf"))
