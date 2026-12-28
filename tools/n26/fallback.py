"""Same absolute path, same feature set, separate Cargo caches."""

import gzip, io, json, hashlib, sys, subprocess as sp, zipfile
from pathlib import Path as P
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board

assert __debug__
out = P("results/open-assembly/n26/history")
w = P("target/ia-pair26").resolve()
t = ext.targets["ia32"]


def describe(b):
    e = board.ELFFile(io.BytesIO(b))
    (f,) = [
        x
        for x in e.get_section_by_name(".symtab").iter_symbols()
        if "4node3run17" in x.name
    ]
    text = e.get_section_by_name(".text")
    i = f["st_value"] - text["sh_addr"]
    code = text.data()[i : i + f["st_size"]]
    asm = [
        f"{x.mnemonic} {x.op_str}"
        for x in Cs(CS_ARCH_X86, CS_MODE_32).disasm(code, f["st_value"])
    ]
    return dict(
        sha=hashlib.sha256(b).hexdigest(),
        run=len(code),
        prologue=asm[:9],
        sections={
            s.name: [s["sh_addr"], s.data_size, hashlib.sha256(s.data()).hexdigest()]
            for s in e.iter_sections()
            if s["sh_flags"] & 2
        },
    )


if __name__ == "__main__":
    paths = "src components assembly platforms apps systems examples/n15 Cargo.toml board.ld".split()
    z = zipfile.ZipFile(
        io.BytesIO(
            sp.check_output(
                [
                    "git",
                    "archive",
                    "--format=zip",
                    "780de0162e1f33b23951d9162620cd6756fdc580",
                    *paths,
                ]
            )
        )
    )
    data = {}
    for label in ("n25", "n26", "closed"):
        for name in z.namelist():
            if name.endswith("/") or "downstream" in P(name).parts:
                continue
            p = w / "source" / name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(z.read(name) if label == "n25" else P(name).read_bytes())
        cache = w / label
        flags = ["--features", "closed-session"] if label == "closed" else []
        ext.cargo(
            w / "source/examples/n15/edge",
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
        for extn, raw in [("elf", b), ("ll", ll.read_bytes())]:
            (out / f"{label}-ia32.{extn}.gz").write_bytes(gzip.compress(raw, mtime=0))
        data[label] = describe(b)
        print(
            label,
            data[label]["run"],
            data[label]["prologue"],
            data[label]["sha"][:10],
            flush=True,
        )
    (out / "ia32.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")
