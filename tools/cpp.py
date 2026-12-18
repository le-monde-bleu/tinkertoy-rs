"""Compile relative paths so the Windows GCC driver can use non-ASCII workspaces."""

import subprocess as sp
from pathlib import Path
import sys

tool = next(Path("target").glob("xpack-arm-*/bin"), None)


def exe(name):
    name = "arm-none-eabi-" + name
    return str(tool / (name + ".exe")) if tool else name


ref = Path("target/ref")
fixed = "--resume-idle" in sys.argv
if fixed:
    import shutil

    if "--demo" in sys.argv or "--eval" in sys.argv:
        raise ValueError("resume-idle requires the normal build")
    # Patch only an isolated copy of the Actuator. Preserve the upstream baseline.
    overlay = Path("target/cpp-fixed/Kernel-Actuator")
    shutil.copytree(ref / "Kernel-Actuator", overlay, dirs_exist_ok=True)
    header = overlay / "Sources/EventDispatcher.hpp"
    old = "using Injector = CooperativeEventHandlerTrampolineContextInjector<EventControlBlock, EventHandlerTrampolineContextBuilder_ARM>;"
    text = header.read_text()
    if text.count(old) != 1:
        raise ValueError("unexpected upstream injector")
    header.write_text(
        text.replace(
            old,
            """struct Injector {
    void operator()(EventControlBlock* prev, EventControlBlock* next) {
        // Main builds idle once. Handler return already restored its saved PSP.
        if (next != prev && next != EventControlBlockMapper{}(0))
            EventHandlerTrampolineContextBuilder_ARM{}(prev, next);
    }
};""",
        )
    )
evaluation = "--eval" in sys.argv
demo = "--demo" in sys.argv
if evaluation and demo:
    raise ValueError("select either demo or eval")
out = Path("target/eval" if evaluation else "target/demo" if demo else "target/cpp")
if fixed:
    out = Path("target/cpp-fixed")
out.mkdir(exist_ok=True)
cpu = ["-mthumb", "-mcpu=cortex-m3", "-march=armv7-m"]
dirs = [
    "Architecture",
    "TinkerLibrary/TinkerLibrary",
    "Scheduler/Sources",
    "Execution/Sources",
    "MemoryAllocator/Sources",
]
flags = (
    cpu
    + [
        "-Os",
        "-ffreestanding",
        "-ffunction-sections",
        "-fdata-sections",
        "-D__KERNEL__",
        "-DKERNEL_DYNAMIC_MALLOC_ENABLED",
        "-DKERNEL_SIMPLE_PANIC",
        "-Wno-psabi",
        "--specs=nosys.specs",
    ]
    + ["-I" + str(ref / d) for d in dirs]
)
if demo:
    flags.remove("-DKERNEL_SIMPLE_PANIC")
    flags.append("-DKERNEL_FORMATTED_PRINT_ENABLED")
if evaluation:
    flags.append("-DRUN_STACK_EXP")


def compile_file(file, tag):
    dest = out / (tag + ".o")
    cpp = file.suffix == ".cpp"
    extra = (
        [
            "-std=gnu++20",
            "-fno-exceptions",
            "-fno-rtti",
            "-fno-unwind-tables",
            "-fno-asynchronous-unwind-tables",
            "-fno-use-cxa-atexit",
        ]
        if cpp
        else ["-std=gnu11"]
    )
    sp.run(
        [exe("g++" if cpp else "gcc"), *flags, *extra, "-c", file, "-o", dest],
        check=True,
    )
    return dest


def compile_dirs(paths, tag):
    sources = [
        p for d in paths for p in sorted(d.rglob("*")) if p.suffix in (".c", ".cpp")
    ]
    assert sources
    return [compile_file(f, tag + str(i)) for i, f in enumerate(sources)]


def crt(n):
    return sp.check_output(
        [exe("gcc"), *cpu, "-print-file-name=crt" + n + ".o"], text=True
    ).strip()


first = [compile_file(ref / "Runtime/ARM/crti.c", "crti"), crt("begin")]
last = [crt("end"), compile_file(ref / "Runtime/ARM/crtn.c", "crtn")]
common = compile_dirs(
    [ref / "Architecture/ARM"] + [ref / d for d in dirs[1:]], "shared"
)
for role, folder in zip(
    ("monitor", "actuator", "gateway"), ("Moisture", "Actuator", "Gateway")
):
    base = ref / ("Kernel-" + folder)
    if fixed:
        if role != "actuator":
            continue
        base = overlay
    objects = compile_dirs([base / "Sources"], role)
    image = out / (role + ".elf")
    sp.run(
        [
            exe("g++"),
            *cpu,
            "-nostdlib",
            "-Wl,--gc-sections",
            "-T",
            base / "Kernel.ld",
            *first,
            *objects,
            *common,
            *last,
            "-lgcc",
            "-o",
            image,
        ],
        check=True,
    )
    sp.run([exe("size"), image], check=True)
