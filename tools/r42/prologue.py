"""Inspect compiler output for a large static adjustment without executing it."""

from certificate import *
import subprocess as sp, tempfile


def main():
    result = {}
    for arch, target in [
        ("arm", "thumbv7m-none-eabi"),
        ("ia32", "i686-unknown-linux-gnu"),
    ]:
        with tempfile.TemporaryDirectory() as temp:
            obj = Path(temp) / "large.o"
            flags = [
                "--edition=2021",
                "--crate-type=lib",
                "--emit=obj",
                "--target=" + target,
                "-Copt-level=s",
                "-Cpanic=abort",
                "-Crelocation-model=static",
            ]
            if arch == "ia32":
                flags.append("-Ctarget-feature=-sse,-sse2")
            sp.run(["rustc", *flags, "tools/r42/large.rs", "-o", obj], check=True)
            e = ELFFile(io.BytesIO(obj.read_bytes()))
            (f,) = [
                x
                for x in e.get_section_by_name(".symtab").iter_symbols()
                if x["st_info"]["type"] == "STT_FUNC" and x["st_size"]
            ]
            section = e.get_section(f["st_shndx"])
            dec = (
                cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
                if arch == "arm"
                else cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
            )
            ops = [
                (i.address, i.mnemonic, i.op_str) for i in dec.disasm(section.data(), 0)
            ]
            require(bool(ops), "empty object")
            result[arch] = dict(
                flags=flags,
                instructions=ops,
                imports=[
                    x.name
                    for x in e.get_section_by_name(".symtab").iter_symbols()
                    if x["st_shndx"] == "SHN_UNDEF" and x.name
                ],
            )
    Path("results/foundation/r42/prologue.json").write_text(
        json.dumps(result, indent=2) + "\n", newline="\n"
    )


if __name__ == "__main__":
    main()
