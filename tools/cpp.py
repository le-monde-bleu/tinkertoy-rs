"""Compile relative paths so the Windows GCC driver can use non-ASCII workspaces."""

import subprocess as sp
from pathlib import Path
import sys
import os
import shutil

tool = next(Path("target").glob("xpack-arm-*/bin"), None)


def exe(name):
    name = "arm-none-eabi-" + name
    return str(tool / (name + ".exe")) if tool else name


ref = Path("target/ref")
fixed = "--resume-idle" in sys.argv
uart = "--uart" in sys.argv
if (fixed or uart) and (
    "--eval" in sys.argv or ("--demo" in sys.argv and not (fixed and uart))
):
    raise ValueError("use both corrections for demo, none for eval")


def patch_uart(header):
    text = header.read_text()
    for old, new in [
        ('#include "Message.hpp"', '#include "Message.hpp"\n#include "uart_rx.hpp"'),
        (
            "PL011::receive(PL011::kUART1, message);",
            "if (!readMessage(message)) return current;",
        ),
        ("PL011::clearRxInterrupt(PL011::kUART1);", ""),
    ]:
        if text.count(old) != 1:
            raise ValueError((header, old))
        text = text.replace(old, new)
    shutil.copyfile(
        Path(__file__).with_name("uart_rx.hpp"), header.with_name("uart_rx.hpp")
    )
    header.write_text(text)


def patch_gateway(header):
    # PL011 RX is level-triggered. Clearing ICR when bytes are still queued
    # can lose the only interrupt for the following request. Mask RX only
    # when there is no buffer owner and re-arm on enqueue.
    text = header.read_text()
    clear = "PL011::clearRxInterrupt(PL011::kUART1);"
    if text.count(clear) != 2:
        raise ValueError(header)
    text = text.replace(clear, "")
    for old, new in [
        (
            "GetTaskController<ThreadController>().getThreadIndex(waitingThread);",
            "waitingThread ? GetTaskController<ThreadController>().getThreadIndex(waitingThread) : 0;",
        ),
        (
            'pwarning("No translator is available to handle the incoming CoAP message.");',
            "PL011::writeRegister16(PL011::kUART1, PL011::Registers::rIMSC, 0);",
        ),
        (
            "kTranslators.enqueue(current);",
            "kTranslators.enqueue(current);\n        PL011::enableRxInterrupt(PL011::kUART1);",
        ),
    ]:
        if text.count(old) != 1:
            raise ValueError(old)
        text = text.replace(old, new)
    header.write_text(text)


def patch_idle(header):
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
if uart:
    out = Path("target/cpp-uart-idle" if fixed else "target/cpp-uart")
elif fixed:
    out = Path("target/cpp-fixed")
if demo and uart:
    out = Path("target/demo-corrected")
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
        [exe("gcc"), *cpu, "-print-file-name=crt" + n + ".o"],
        encoding="mbcs" if os.name == "nt" else None,
        text=True,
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
    if uart or fixed:
        if not uart and role != "actuator":
            continue
        # Preserve target/ref and the unmodified baseline binaries.
        overlay = out / base.name
        shutil.copytree(base, overlay, dirs_exist_ok=True)
        base = overlay
        header = base / "Sources/EventDispatcher.hpp"
        if uart and role == "gateway":
            patch_gateway(base / "Sources/ThreadDispatcher.hpp")
        elif uart:
            patch_uart(header)
        if fixed and role == "actuator":
            patch_idle(header)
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
