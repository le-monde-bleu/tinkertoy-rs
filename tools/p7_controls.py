"""Remove checkout paths from non-loadable Zephyr debug sections before running."""
from pathlib import Path
import subprocess as sp

from measure import ELFFile


def loaded(path):
    with path.open("rb") as f:
        elf = ELFFile(f)
        return [(s["p_vaddr"], s["p_paddr"], s["p_memsz"], s["p_flags"], s.data())
                for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]


if __name__ == "__main__":
    objcopy = next(Path("target").glob("xpack-arm-*/bin/arm-none-eabi-objcopy.exe"))
    for role in ("monitor", "actuator", "gateway"):
        image = Path("target/zephyr", role + ".elf")
        original = Path("target/rtos/z-" + role + "/zephyr/zephyr.elf")
        sp.run([objcopy, "--strip-debug", original, image], check=True)
        if not loaded(image) or loaded(image) != loaded(original):
            raise RuntimeError(image)
        print("identical load segments", image)
