"""Compare actual ARM object sizes. No host pointer sizes enter the results."""

import csv, subprocess as sp, sys
from pathlib import Path

sys.path.insert(0, str(Path(".emu").resolve()))
from elftools.elf.elffile import ELFFile

root = Path("target")
results = root / "results"
results.mkdir(exist_ok=True)
gcc = next(root.glob("xpack-arm-*/bin/arm-none-eabi-g++.exe"), "arm-none-eabi-g++")
cpp = "#include <sys/types.h>\n#include <cstring>\n#include <MemoryAllocator/BinaryBuddyAllocator.hpp>\n"
rust = '#![no_std]\n#[path="memory_probe.rs"] mod memory;\n'
(root / "memory_probe.rs").write_bytes(Path("components/memory/src/memory.rs").read_bytes())
for levels in range(3, 12):
    nodes = 2**levels - 1
    bits = (nodes + 7) // 8
    cpp += f"char book{levels}[sizeof(StaticBitVector<{nodes}>)];\nchar obj{levels}[sizeof(BinaryBuddyAllocator<{levels-1},16>)];\n"
    rust += f"#[no_mangle] pub static obj{levels}: [u8;core::mem::size_of::<memory::Buddy<{bits}>>()]=[0;core::mem::size_of::<memory::Buddy<{bits}>>()];\n"
(root / "probe.cpp").write_text(cpp)
(root / "probe.rs").write_text(rust)
sp.run(
    [
        gcc,
        "-mcpu=cortex-m3",
        "-mthumb",
        "-std=gnu++20",
        "-D__KERNEL__",
        "-Itarget/ref/MemoryAllocator/Sources",
        "-Itarget/ref/TinkerLibrary/TinkerLibrary",
        "-Itarget/ref/Architecture",
        "-c",
        "target/probe.cpp",
        "-o",
        "target/probe-cpp.o",
    ],
    check=True,
)
sp.run(["rustc","--edition=2021","--target","thumbv7m-none-eabi",
        "--crate-type=rlib","--crate-name=tt_foundation","foundation/src/lib.rs",
        "-o","target/libtt_foundation.rlib"],check=True)
sp.run(
    [
        "rustc","--extern","tt_foundation=target/libtt_foundation.rlib",
        "--edition=2021",
        "--crate-type=lib",
        "--target",
        "thumbv7m-none-eabi",
        "--emit=obj",
        "-A",
        "dead_code",
        "target/probe.rs",
        "-o",
        "target/probe-rust.o",
    ],
    check=True,
)


def sizes(lang):
    with open(f"target/probe-{lang}.o", "rb") as f:
        return {
            s.name: s["st_size"]
            for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
        }


c, r = sizes("cpp"), sizes("rust")
with (results / "buddy.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(
        [
            "levels",
            "cpp_bitmap",
            "rust_bitmap",
            "cpp_object",
            "rust_object",
            "paper_linux_formula",
        ]
    )
    for n in range(3, 12):
        writer.writerow(
            [n, c[f"book{n}"], (2**n - 1 + 7) // 8, c[f"obj{n}"], r[f"obj{n}"], 16 * n]
        )
