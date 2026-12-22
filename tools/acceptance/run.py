"""Matched ARM FIFO kernels. Run from the repository root."""

import hashlib, json, subprocess as sp, sys
from pathlib import Path

sys.path.insert(0, "tools")
from board import device, receive
from measure import ELFFile

src = Path("tools/acceptance")
r18 = "--r18" in sys.argv
out = Path("target/matched18" if r18 else "target/matched")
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
if r18:
    import io, time, zipfile, tarfile, shutil

    sys.path.insert(0, "tools/route_a")
    from stage import ATTR_ROOT

    dest = ATTR_ROOT / "fifo"
    dest.mkdir(parents=True, exist_ok=True)
    prior = "ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56"
    pins = {
        "Scheduler": "aeda1941af4f819eed57540ed9b8c55486af6724",
        "Architecture": "72dc2001db8a540cd04f89c7f0a62dc608892fac",
        "TinkerLibrary": "c849f0b402e4015ecae6e7c0bfa1017c982d87ef",
    }
    for key, pin in pins.items():
        root = Path("target/ref") / key
        with tarfile.open(root.with_suffix(".tar")) as tar:
            assert tar.pax_headers["comment"] == pin
            for member in tar:
                if member.isfile():
                    assert (root / member.name).read_bytes() == tar.extractfile(
                        member
                    ).read(), member.name
    with zipfile.ZipFile(
        io.BytesIO(sp.check_output(["git", "archive", "--format=zip", prior, "src"]))
    ) as z:
        z.extractall(out / "pre")
    pre = out / "libprior.rlib"
    run(
        *rs,
        "--crate-name=tinkertoy_rs",
        "--crate-type=rlib",
        out / "pre/src/lib.rs",
        "-o",
        pre,
    )
    (dest / "pins.json").write_text(json.dumps(dict(pins, pre=prior), indent=2) + "\n")
for n in (2, 4):
    seq = list(trace(n))
    langs = ["cpp", "rust"]
    if r18:
        langs.append("pre")
        if n == 2:
            langs.extend(["local", "domain", "borrow", "cell"])
    for lang in langs:
        probe = lang not in ("cpp", "rust", "pre")
        if probe:
            seq = [
                (
                    i,
                    (
                        int(lang == "local" or i % 2 == 0)
                        if lang in ("local", "domain")
                        else i ^ (i + 1)
                    ),
                )
                for i in range(32)
            ]
        if r18:
            start = time.perf_counter_ns()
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
                f"tinkertoy_rs={pre if lang=='pre' else lib}",
                "--cfg",
                lang if probe else "two" if n == 2 else "four",
                (
                    Path("tools/route_a/attribution/probe.rs")
                    if probe
                    else src / "pair.rs"
                ),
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
        if r18:
            elapsed = (time.perf_counter_ns() - start) // 1000
        with image.open("rb") as file:
            elf = ELFFile(file)
            sections = [
                s for s in elf.iter_sections() if s["sh_flags"] & 2 and s.data_size
            ]
            assert all(s.name in (".text", ".ARM.exidx", ".bss") for s in sections)
            flash = sum(s.data_size for s in sections if s.name != ".bss")
            ram = sum(s.data_size for s in sections if s.name == ".bss")
        peaks = []
        for i in range(3):
            with device(out.name, name) as sock:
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
        if r18:
            data[name]["build_us"] = elapsed
            shutil.copyfile(image, dest / image.name)
            for j in range(1, 4):
                f = out / f"{name}-{j}.ram"
                shutil.copyfile(f, dest / f.name)
            (dest / f"{name}.json").write_text(json.dumps(seq) + "\n")
        print(name, data[name], flush=True)
    (out / f"events{n}.json").write_text(json.dumps(list(trace(n))) + "\n")
(out / "metrics.json").write_text(json.dumps(data, indent=2) + "\n")

if r18:
    shutil.copyfile(out / "metrics.json", dest / "metrics.json")
