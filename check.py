"""Run the linked Thumb image without peripheral emulation."""
import struct
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / ".emu"))
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_INTR
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_M3

cpu = Uc(UC_ARCH_ARM, UC_MODE_MCLASS | UC_MODE_THUMB)
cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M3)
cpu.mem_map(0, 65536)
cpu.mem_map(0x20000000, 8192)
with (root / "target/thumbv7m-none-eabi/release/examples/firmware").open("rb") as file:
    elf = ELFFile(file)
    for section in elf.iter_sections():
        if section["sh_flags"] & 2 and section.data_size:
            cpu.mem_write(section["sh_addr"], section.data())
            print(section.name, section.data_size, "bytes")

sp, reset = struct.unpack("<II", cpu.mem_read(0, 8))
if sp != 0x20002000 or reset & 1 == 0:
    raise SystemExit(f"invalid vectors {sp:x}, {reset:x}")
result = []

def stop(machine, interrupt, _):
    result.append((interrupt, machine.reg_read(UC_ARM_REG_R0)))
    machine.emu_stop()

cpu.hook_add(UC_HOOK_INTR, stop)
cpu.reg_write(UC_ARM_REG_SP, sp)
cpu.emu_start(reset, 0x10000, count=100000)
if result != [(7, 0x124134)]:
    raise SystemExit(f"unexpected stop or trace {result}")
print("Cortex-M3 PASS  1 2 4 1 3 4")
