"""Fixed-path constructor controls, and archived sixth-round ELF attribution."""

import sys, io, zipfile, subprocess as sp, json, hashlib, gzip, re
from pathlib import Path as P
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board

assert __debug__
out = P("results/open-assembly/n26/history")
out.mkdir(parents=True, exist_ok=True)


def details(b):
    elf = board.ELFFile(io.BytesIO(b))
    sec = elf.get_section_by_name(".text")
    syms = {
        re.sub(r"17h[0-9a-f]+E$", "", s.name): s["st_size"]
        for s in elf.get_section_by_name(".symtab").iter_symbols()
        if s["st_size"] and s["st_info"]["type"] == "STT_FUNC"
    }
    (fn,) = [
        s
        for s in elf.get_section_by_name(".symtab").iter_symbols()
        if "4node3run17" in s.name
    ]
    addr = fn["st_value"] & ~1
    i = addr - sec["sh_addr"]
    code = sec.data()[i : i + fn["st_size"]]
    asm = [
        f"{x.mnemonic} {x.op_str}"
        for x in Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(code, addr)
    ]
    return dict(
        sha=hashlib.sha256(b).hexdigest(),
        sections={
            s.name: s.data_size for s in elf.iter_sections() if s["sh_flags"] & 2
        },
        symbols=syms,
        prologue=asm[:9],
        calls=[x for x in asm if x.startswith("bl ")][:16],
        run=len(code),
    )


def main():
    data = {}
    zipname = P(sys.argv[1])
    z = zipfile.ZipFile(zipname)
    root = "external-4/sixth/"
    for name in ("F", "fallback"):
        b = z.read(root + "out/" + name + "/edge/thumbv7m-none-eabi/release/node")
        data[name] = details(b)
    paths = "src components assembly platforms apps systems examples/n15 Cargo.toml board.ld".split()
    w = P("target/attribution26").resolve()
    src = w / "source"
    source = "examples/n15/edge/system.rs"
    for label, ref in [
        ("direct", "83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4"),
        ("block", None),
        ("ungrouped", None),
        ("n25", "780de0162e1f33b23951d9162620cd6756fdc580"),
        ("n26", "work"),
        ("closed", None),
    ]:
        if ref:
            files = zipfile.ZipFile(
                io.BytesIO(
                    sp.check_output(
                        [
                            "git",
                            "archive",
                            "--format=zip",
                            "HEAD" if ref == "work" else ref,
                            *paths,
                        ]
                    )
                )
            )
            for name in files.namelist():
                if name.endswith("/") or "downstream" in P(name).parts:
                    continue
                p = src / name
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(
                    P(name).read_bytes() if ref == "work" else files.read(name)
                )
        if label == "direct":
            old = (src / source).read_text()
            assert old == z.read(root + "F/" + source).decode().replace("\r", "")
            r = z.read(root + "R/" + source).decode().replace("\r", "")
            assert (
                old[old.index("    let mut pool =") :]
                == r[r.index("    let mut pool =") :]
            )
        if label in ("block", "ungrouped"):
            # Only the WithQueue startup from the reference. No archive scripts.
            init = r[r.index("    let mut buffers=") : r.index("    let mut pool =")]
            if label == "ungrouped":
                init = (
                    init.replace("let mut sessions={", "")
                    .replace("let s=control::", "let mut sessions=control::")
                    .replace("        s\n    };", "")
                )
            s = (
                old[: old.index("    let mut buffers =")]
                + init
                + old[old.index("    let mut pool =") :]
            )
            (src / source).write_text(s, newline="\n")
        cache = w / label
        t = ext.targets["arm"]
        flags = ["--features", "closed-session"] if label == "closed" else []
        ext.cargo(
            src / "examples/n15/edge",
            "rustc",
            "--release",
            "--frozen",
            "--target",
            t,
            *flags,
            "--",
            "--emit=llvm-ir,link",
            extra={"CARGO_TARGET_DIR": str(cache)},
        )
        d = cache / t / "release"
        b = (d / "node").read_bytes()
        (ll,) = [
            p
            for p in (d / "deps").glob("node-*.ll")
            if p.with_suffix("").read_bytes() == b
        ]
        ir = ll.read_bytes()
        (out / (label + ".elf.gz")).write_bytes(gzip.compress(b, mtime=0))
        (out / (label + ".ll.gz")).write_bytes(gzip.compress(ir, mtime=0))
        item = details(b)
        data[label] = item
        print(
            label,
            item["sections"][".text"],
            item["run"],
            item["prologue"][:5],
            flush=True,
        )
    (out / "history.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")


if __name__ == "__main__":
    main()
