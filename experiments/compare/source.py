"""Source manifest and Cortex-M3 layout probes, no host sizeof."""

import sys, re, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

sys.path.insert(0, str(r.deps.parent / ".emu"))
from elftools.elf.elffile import ELFFile

w = P(sys.argv[1])
out = w / "out"
base = w / "systems/irrigation/src"
old = r.read(w / "experiments/p10/results/report.json")["counts"]["cpp_nodes"]["inputs"]


def sloc(p, start=1, end=None):
    s = p.read_bytes().replace(b"\r\n", b"\n")
    if p.is_relative_to(r.cpp):
        assert r.hashlib.sha256(s).hexdigest() == old[p.relative_to(r.cpp).as_posix()]
    t = re.sub(r"/\*.*?\*/", "", s.decode("utf8", "replace"), flags=re.S)
    return sum(bool(l.split("//")[0].strip()) for l in t.splitlines()[start - 1 : end])


# Disjoint kernel-side slices. Task entry shims and client stubs counted in broad view only.
slices = {
    "monitor": {
        "state": "45-50",
        "mapper": "11-13 94-109",
        "dispatch": "74-77 110-113",
        "isr": "78-93",
        "init": "65-72",
        "startup": "51-64 73 114",
        "event_port": "15-26",
        "lib": "11-32",
    },
    "actuator": {
        "state": "43-48",
        "mapper": "11-13 95-113",
        "dispatch": "87-90 93-94 114-115",
        "isr": "49-63 91-92",
        "init": "78-85",
        "startup": "64-77 86 116",
        "event_port": "15-26",
        "lib": "11-32",
    },
    "gateway": {
        "state": "46-48",
        "mapper": "11-38",
        "dispatch": "81-100 102-103 106-107",
        "isr": "101 104-105",
        "startup": "49-69 108",
        "lib": "33-104",
    },
}
separate = (w / "systems/gateway/src/main.rs").exists()
if separate:
    base = w / "systems"
    # Physical kernel-side slices; the broad view also includes client shims.
    slices = {
        "monitor": dict(main="12-18 41-96", event_port="16-35", wire="23-29"),
        "actuator": dict(main="12-18 42-98", event_port="16-35", wire="23-29"),
        "gateway": dict(main="5-13 20-94 126-144", lib="1-24", controller="1-117"),
    }
    shared = {
        "event_port": base / "shared/event_port.rs",
        "wire": base / "shared/wire/src/lib.rs",
    }
    files = {}
cost = {}
for role, folder in zip(
    ["monitor", "actuator", "gateway"], ["Moisture", "Actuator", "Gateway"]
):
    root = r.cpp / ("Kernel-" + folder) / "Sources"
    cpp = {
        p.name: sloc(p)
        for p in sorted(root.iterdir())
        if p.suffix in (".hpp", ".cpp")
        and p.name
        not in ("User.cpp", "User.hpp", "Bootloader.cpp", "CoAP.hpp", "Message.hpp")
    }
    if separate:
        src = base / role / "src"
        paths = {
            "main": src / "main.rs",
            **(
                shared
                if role != "gateway"
                else {"lib": src / "lib.rs", "controller": src / "controller.rs"}
            ),
        }
        rs = {k: sloc(p, 23 if k == "wire" else 1) for k, p in paths.items()}
        files.update({p: rs[k] for k, p in paths.items()})
        narrow = {}
        for part, spans in slices[role].items():
            chosen = set()
            for span in spans.split():
                a, b = map(int, span.split("-"))
                lines = set(range(a, b + 1))
                assert chosen.isdisjoint(lines)
                chosen.update(lines)
            narrow[part] = sum(sloc(paths[part], n, n) for n in chosen)
        cost[role] = dict(
            slices=slices[role],
            kernel=narrow,
            kernel_total=sum(narrow.values()),
            cpp=cpp,
            rust=rs,
            cpp_total=sum(cpp.values()),
            rust_total=sum(rs.values()),
        )
        continue
    rs = {role + ".rs": sloc(base / (role + ".rs"))}
    if role == "gateway":
        rs.update(
            lib=sloc(base / "lib.rs", 2, 3)
            + sloc(base / "lib.rs", 6, 10)
            + sloc(base / "lib.rs", 33)
        )
    else:
        rs.update(
            event_port=sloc(base / "event_port.rs"),
            lib=sloc(base / "lib.rs", 2, 5) + sloc(base / "lib.rs", 11, 32),
        )
    narrow = {}
    for label, spans in slices[role].items():
        file = label if label in ("event_port", "lib") else role
        narrow[label] = sum(
            sloc(base / (file + ".rs"), int(k.split("-")[0]), int(k.split("-")[-1]))
            for k in spans.split()
        )
    cost[role] = dict(
        slices=slices[role],
        kernel=narrow,
        kernel_total=sum(narrow.values()),
        cpp=cpp,
        rust=rs,
        cpp_total=sum(cpp.values()),
        rust_total=sum(rs.values()),
    )
cost["unique_rust"] = (
    sum(files.values())
    if separate
    else sum(sloc(p) for p in base.glob("*.rs") if p.stem != "protocol")
)
cost["unique_cpp"] = sum(x["cpp_total"] for x in list(cost.values())[:3])
r.write(out / "cost.json", cost)
print(cost)
c = "#include <sys/types.h>\n#include <cstring>\n#include <MemoryAllocator/BinaryBuddyAllocator.hpp>\n"
rs = '#![no_std]\n#[path="modules/src/memory/mod.rs"] mod memory;\n'
for n in range(3, 13):
    b = 2 ** (n - 3)
    c += f"char book{n}[sizeof(StaticBitVector<{2**n-1}>)]; char obj{n}[sizeof(BinaryBuddyAllocator<{n-1},16>)];\n"
    rs += f"""#[no_mangle] pub static obj{n}:memory::Buddy<{b}>=memory::Buddy::new(16,{2**(n-1)});
#[no_mangle] pub static book{n}:[u8;{b}]=[0;{b}];\n"""
(w / "probe.cpp").write_text(c)
(w / "probe.rs").write_text(rs)
gcc = next(r.cpp.parent.glob("xpack-arm-*/bin/arm-none-eabi-g++.exe"))
sp.run(
    [
        gcc,
        "-mcpu=cortex-m3",
        "-mthumb",
        "-std=gnu++20",
        "-D__KERNEL__",
        *[
            "-I" + str(r.cpp / k)
            for k in [
                "MemoryAllocator/Sources",
                "TinkerLibrary/TinkerLibrary",
                "Architecture",
            ]
        ],
        "-c",
        "probe.cpp",
        "-o",
        "cpp.o",
    ],
    cwd=w,
    check=True,
)
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--crate-type=lib",
        "--target",
        "thumbv7m-none-eabi",
        "--emit=obj",
        "-Adead_code",
        "probe.rs",
        "-o",
        "rust.o",
    ],
    cwd=w,
    check=True,
)


def sizes(name):
    with (w / name).open("rb") as f:
        return {
            s.name: s["st_size"]
            for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
        }


a, b = sizes("cpp.o"), sizes("rust.o")
rows = [
    [n, a[f"book{n}"], b[f"book{n}"], a[f"obj{n}"], b[f"obj{n}"], 16 * n]
    for n in range(3, 13)
]
print(rows)
r.write(
    out / "buddy.json",
    dict(
        columns="levels cpp_book rust_field cpp_object rust_object paper_linux".split(),
        rows=rows,
    ),
)
