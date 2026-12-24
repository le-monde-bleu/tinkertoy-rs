"""Check controlled client inputs, exact serial traces and independent linkage."""

import csv, json, sys, shutil, subprocess as sp, tempfile, time, hashlib
from pathlib import Path
from image import ROOT, build

sys.path.insert(0, str(ROOT / "target/r38/.emu"))
from elftools.elf.elffile import ELFFile

W = ROOT / "target/r38"
OUT = ROOT / "results/foundation/r38"
OUT.mkdir(exist_ok=True, parents=True)


def run(arch, p):
    if arch == "ia32":
        return sp.check_output(
            ["node", ROOT / "tools/r38/boot.mjs", p], cwd=W, timeout=40
        )
    qemu = next((W / "target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"))
    log = p.with_suffix(".serial")
    if log.exists():
        raise FileExistsError(log)
    with sp.Popen(
        [
            qemu,
            "-M",
            "lm3s811evb",
            "-cpu",
            "cortex-m3",
            "-monitor",
            "none",
            "-display",
            "none",
            "-kernel",
            p,
            "-serial",
            "file:" + log.name,
            "-serial",
            "null",
        ],
        cwd=p.parent,
    ) as proc:
        try:
            for i in range(240):
                if log.exists() and b"DONE\n" in log.read_bytes():
                    return log.read_bytes()
                if proc.poll() is not None:
                    break
                time.sleep(0.05)
            raise RuntimeError(log.read_bytes() if log.exists() else "no console")
        finally:
            proc.terminate()


def reject(d):
    cases = {
        "unsafe": (
            'pub fn bad(){unsafe { core::arch::asm!("nop") }}',
            "usage of an `unsafe` block",
        ),
        "native": (
            '#[link(name="foreign")] extern "C" {}',
            "client not reviewed for linking",
        ),
        "private": ("use tt_foundation::runtime;", "E0603"),
        "cap": ("fn bad(){let _=tt_foundation::Console{_private:()};}", "E0451"),
        "dep": ("extern crate tinkertoy_rs;", "E0463"),
        "send": (
            "fn require<T: Send>() {} fn bad(){require::<tt_foundation::Thread>()}",
            "E0277",
        ),
        "sync": (
            "fn require<T: Sync>() {} fn bad(){require::<tt_foundation::Thread>()}",
            "E0277",
        ),
        "relax": ("#![allow(unsafe_code)]", "E0453"),
        "link": ('#[link_section=".vectors"] pub static X:u32=0;', "link_section"),
        "symbol": ("#[no_mangle] pub fn boot(){}", "no_mangle"),
    }
    report = []
    for name, (snippet, needle) in cases.items():
        src = d / (name + ".rs")
        src.write_text("#![no_std]\n" + snippet + "\n")
        r = sp.run(
            [sys.executable, ROOT / "tools/r38/image.py", "arm", src, d / "bad.elf"],
            capture_output=True,
        )
        assert (
            r.returncode
            and needle.encode() in r.stderr
            and not (d / "bad.elf").exists()
        ), (name, r.stderr[:400])
        report.append([name, needle])
    (OUT / "rejections.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    result = []
    links = []
    if not __debug__:
        raise RuntimeError("assertions required")
    with tempfile.TemporaryDirectory() as name:
        d = Path(name)
        for mode, expected in [
            ("event", b"SAMPLE\nALARM\nDONE\n"),
            ("thread", b"A1\nB1\nA2\nB2\nB3\nDONE\n"),
        ]:
            source = d / (mode + ".rs")
            shutil.copyfile(ROOT / "tools/r38/clients" / source.name, source)
            for arch in ("arm", "ia32"):
                image = d / (arch + mode + ".elf")
                build(source, arch, image)
                got = run(arch, image)
                print(arch, mode, got, flush=True)
                assert got == expected
                with image.open("rb") as f:
                    elf = ELFFile(f)
                    names = []
                    for sym in elf.get_section_by_name(".symtab").iter_symbols():
                        if not sym.name:
                            continue
                        assert sym["st_shndx"] != "SHN_UNDEF", sym.name
                        if sym["st_size"] or sym["st_info"]["bind"] == "STB_GLOBAL":
                            names.append(sym.name)
                            links.append(
                                [arch, mode, sym.name, sym["st_value"], sym["st_size"]]
                            )
                    assert not any("tinkertoy_rs" in n for n in names)
                    assert ("reset" if arch == "arm" else "_start") in names
                    sections = [s for s in elf.iter_sections() if s["sh_flags"] & 2]
                    size = sum(
                        s["sh_size"] for s in sections if s["sh_type"] != "SHT_NOBITS"
                    )
                    ram = sum(s["sh_size"] for s in sections if s["sh_flags"] & 1)
                result.append(
                    [
                        arch,
                        mode,
                        got.decode().strip().replace("\n", ","),
                        size,
                        ram,
                        hashlib.sha256(image.read_bytes()).hexdigest(),
                    ]
                )
        reject(d)
    with (OUT / "linked.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("arch mode symbol address bytes".split())
        writer.writerows(links)
    with (OUT / "external.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("arch mode serial initialized writable elf".split())
        writer.writerows(result)


if __name__ == "__main__":
    main()
