"""Check the live window written by boot and dispatch, without injecting window data."""

from certificate import *
import struct, unicorn as u
from unicorn import arm_const as a, x86_const as x


def observe(data, key):
    report = inspect_image(data, key)
    areas = {r["name"]: r for r in report["areas"]}
    arch, mode = key.split("-")
    arm = arch == "arm"
    e = ELFFile(io.BytesIO(data))
    symbols = {
        s.name: s["st_value"] for s in e.get_section_by_name(".symtab").iter_symbols()
    }
    cpu = (
        u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        if arm
        else u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
    )
    if arm:
        cpu.mem_map(0, 65536)
        cpu.mem_map(0x20000000, 65536)
        end, pc, result = 0xF000, a.UC_ARM_REG_PC, a.UC_ARM_REG_R0
    else:
        cpu.mem_map(0x100000, 0x100000)
        end, pc, result = 0x1F0000, x.UC_X86_REG_EIP, x.UC_X86_REG_EAX
    for s in e.iter_segments():
        if s["p_type"] == "PT_LOAD" and s["p_filesz"]:
            cpu.mem_write(s["p_vaddr"], s.data())
    records = []

    def call(action, owner, sp=0):
        boot = action == "boot"
        if not boot:
            cpu.mem_write(
                sp + (32 if arm else 28), struct.pack("<I", int(action == "exit"))
            )
        if arm:
            cpu.reg_write(a.UC_ARM_REG_SP, areas["MSP"]["high"])
            cpu.reg_write(a.UC_ARM_REG_LR, end + 1)
            cpu.reg_write(a.UC_ARM_REG_R0, sp)
            cpu.reg_write(a.UC_ARM_REG_R1, 11)
            entry = symbols["boot" if boot else "handle"]
        else:
            top = areas["bootstrap" if boot else "kernel"]["high"]
            args = (
                struct.pack("<I", end)
                if boot
                else struct.pack("<IIIII", end, sp, 255, 0, 0)
            )
            cpu.mem_write(top - len(args), args)
            cpu.reg_write(x.UC_X86_REG_ESP, top - len(args))
            entry = symbols["setup" if boot else "route"]
        cpu.emu_start(entry | int(arm), end, count=50000)
        require(cpu.reg_read(pc) == end, "dispatch did not return")
        out = cpu.reg_read(result)
        region = areas["task" + str(owner)]
        low, high = struct.unpack("<II", cpu.mem_read(symbols["TT_WINDOW"], 8))
        require(
            (low, high) == (region["low"] + 32, region["high"] - (32 if arm else 12)),
            "window owner",
        )
        require(low <= out + 32 <= high, "restored frame")
        records.append(
            dict(action=action, owner=owner, restored=out, window=[low, high])
        )
        return out

    sp = call("boot", 0)
    if mode != "event":
        first = 0 if mode == "fifo" else 1
        sp = call("yield", first, sp)
        sp = call("exit", first ^ 1, sp)
        call("yield", first ^ 1, sp)
    return records
