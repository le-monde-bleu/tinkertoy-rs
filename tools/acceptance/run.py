"""Matched ARM FIFO kernels. Run from the repository root."""

import hashlib, json, subprocess as sp, sys
from pathlib import Path

sys.path.insert(0, "tools")
from board import device, receive
from measure import ELFFile

src = Path("tools/acceptance")
out = Path("target/matched")
out.mkdir(exist_ok=True)
cc = next(Path("target").glob("xpack-arm-*/bin/arm-none-eabi-gcc.exe"))
flags = [
    cc,
    "-mcpu=cortex-m3",
    "-mthumb",
    "-Os",
    "-ffunction-sections",
    "-fdata-sections",
]
rs = [
    "rustc",
    "--edition=2021",
    "--target",
    "thumbv7m-none-eabi",
    "-Cpanic=abort",
    "-Copt-level=s",
    "-Ccodegen-units=1",
]


def run(*args):
    sp.run(args, check=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trace(n):
    q = list(range(n))
    yield from ((i, 0) for i in range(n))

    def rotate():
        q.append(q.pop(0))
        return 10, q[0]

    for i in range(n * 3):
        yield rotate()
        saved = q.pop(0)
        yield 11, q[0]
        yield rotate()
        q.append(saved)
        yield 20 + saved, q[0]
    while len(q) > 1:
        q.pop(0)
        yield 12, q[0]
    yield 12, 254


run(*flags, "-c", src / "driver.c", "-o", out / "driver.o")
lib = out / "libtinkertoy_rs.rlib"
run(*rs, "--crate-name=tinkertoy_rs", "--crate-type=rlib", "src/lib.rs", "-o", lib)
data = {}
for n in (2, 4):
    seq = list(trace(n))
    for lang in ("cpp", "rust"):
        name = f"{lang}{n}"
        obj = out / (name + (".o" if lang == "cpp" else ".a"))
        if lang == "cpp":
            run(
                *flags,
                "-std=gnu++20",
                "-D__KERNEL__",
                "-fno-exceptions",
                "-fno-rtti",
                "-Itarget/ref/Scheduler/Sources",
                "-Itarget/ref/TinkerLibrary/TinkerLibrary",
                "-Itarget/ref/Architecture",
                f"-DCOUNT={n}",
                "-c",
                src / "pair.cpp",
                "-o",
                obj,
            )
        else:
            run(
                *rs,
                "--crate-type=staticlib",
                "-Clto=yes",
                "--extern",
                f"tinkertoy_rs={lib}",
                "--cfg",
                "two" if n == 2 else "four",
                src / "pair.rs",
                "-o",
                obj,
            )
        image = out / (name + ".elf")
        run(
            *flags,
            "-nostartfiles",
            "--specs=nosys.specs",
            "-Wl,--gc-sections",
            "-T",
            src / "pair.ld",
            out / "driver.o",
            obj,
            "-o",
            image,
        )
        with image.open("rb") as file:
            elf = ELFFile(file)
            sections = [
                s for s in elf.iter_sections() if s["sh_flags"] & 2 and s.data_size
            ]
            assert all(s.name in (".text", ".ARM.exidx", ".bss") for s in sections)
            flash = sum(s.data_size for s in sections if s.name != ".bss")
            ram = elf.get_section_by_name(".bss").data_size
        peaks = []
        for i in range(3):
            with device("matched", name) as sock:
                for op, expected in seq:
                    sock.sendall(bytes([op]))
                    receive(sock, bytes([expected]))
            raw = image.with_suffix(".ram").read_bytes()
            (out / f"{name}-{i+1}.ram").write_bytes(raw)
            assert len(raw) == 8192
            peaks.append(len(raw[-2048:].lstrip(b"\xa5")))
        assert 0 < min(peaks) <= max(peaks) < 2048
        data[name] = dict(
            flash=flash, static_ram=ram, msp=peaks, steps=len(seq), sha256=sha(image)
        )
        print(name, data[name], flush=True)
    (out / f"events{n}.json").write_text(json.dumps(seq) + "\n")
(out / "metrics.json").write_text(json.dumps(data, indent=2) + "\n")
