"""Guard GPR-only context switches against unexpected SIMD code generation."""

import re
from measure import ELFFile
import capstone as cs


def vector_count(data):
    """Linear scan of the complete instruction section, not reachability analysis."""
    md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
    seen = hits = 0
    for i in md.disasm(data, 0):
        seen += i.size
        if (
            re.search(r"\b(?:[xyz]?mm\d+|st\(\d+\))", i.op_str)
            or i.mnemonic.startswith("f")
            or i.mnemonic in ("emms", "ldmxcsr", "stmxcsr", "vzeroupper", "vzeroall")
        ):
            hits += 1
    if not data or seen != len(data):
        raise ValueError(("incomplete IA-32 decode", seen, len(data)))
    return hits


def check(folder):
    for name in (
        "kernel",
        "monitor",
        "actuator",
        "gateway",
        "lifecycle",
        "dynamic",
        "retained",
    ):
        with (folder / (name + ".elf")).open("rb") as f:
            hits = vector_count(ELFFile(f).get_section_by_name(".text").data())
            if hits:
                raise ValueError(
                    (name, "floating point or SIMD in GPR-only image", hits)
                )
    print("PASS IA-32 instruction scan (7 images)")
