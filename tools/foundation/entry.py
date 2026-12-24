"""Replay just the software part of normal exception entry. No peripheral model."""

from audit import ARCHIVE
from measure import ROOT, OUT, ELFFile, a, x, u, table, sha
import struct


def observe(arch, case, image):
    arm = arch == "arm"
    with image.open("rb") as f:
        e = ELFFile(f)
        cpu = (
            u.Uc(u.UC_ARCH_ARM, u.UC_MODE_MCLASS | u.UC_MODE_THUMB)
            if arm
            else u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
        )
        cpu.mem_map(0, 0x200000)
        if arm:
            cpu.mem_map(0x20000000, 8192)
        for seg in e.iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_filesz"]:
                cpu.mem_write(seg["p_vaddr"], seg.data())
        symbols = {
            s.name: s["st_value"]
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_value"]
        }
        linked = [
            [arch, case, hex(s["st_value"]), s["st_size"], s.name]
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_info"]["type"] == "STT_FUNC" and s["st_value"]
        ]
        if arm:
            task_top = e.get_section_by_name(".stacks")["sh_addr"] + 1040
            kernel_top = 0x20002000
            pc, sp = a.UC_ARM_REG_PC, a.UC_ARM_REG_SP
            cpu.reg_write(sp, kernel_top)
            cpu.reg_write(a.UC_ARM_REG_PSP, task_top - 32)
            cpu.reg_write(a.UC_ARM_REG_LR, 0xFFFFFFFD)
            start, end = symbols["switch"] | 1, symbols["handle"] & ~1
        else:
            task_top = next(v for k, v in symbols.items() if "STACKS" in k) + 4096
            kernel_top = symbols["kernel_top"]
            pc, sp = x.UC_X86_REG_EIP, x.UC_X86_REG_ESP
            cpu.reg_write(sp, task_top - 12)
            start, end = symbols["stub32"], symbols["route"]
    writes = []
    cpu.hook_add(
        u.UC_HOOK_MEM_WRITE, lambda c, t, addr, n, val, user: writes.append((addr, n))
    )
    cpu.emu_start(start, end, count=40)
    assert cpu.reg_read(pc) == end
    hardware = 32 if arm else 12
    frame = (
        cpu.reg_read(a.UC_ARM_REG_R0)
        if arm
        else struct.unpack("<I", cpu.mem_read(cpu.reg_read(sp) + 4, 4))[0]
    )
    assert frame == task_top - hardware - 32
    actual = {
        i for addr, n in writes for i in range(addr, addr + n) if frame <= i < task_top
    }
    assert actual == set(range(frame, frame + 32))
    return [
        arch,
        case,
        sha(image),
        hardware,
        len(actual),
        task_top - frame,
        kernel_top - cpu.reg_read(sp),
        hex(end),
    ], linked


def check():
    rows = []
    symbols = []
    for arch, name, p in [
        ("arm", s, ROOT / "target/rust" / (s + ".elf"))
        for s in ["monitor", "actuator", "gateway"]
    ] + [
        (a, r, ARCHIVE / "comparison" / a / r / "full" / f)
        for a in ["arm", "ia32"]
        for r, f in [("default", "lifecycle.elf"), ("edge", "monitor.elf")]
    ]:
        row, funcs = observe(arch, name, p)
        rows.append(row)
        symbols.extend(funcs)
    table(
        "entry.csv",
        "arch case sha256 assumed_hw measured_save task_delta kernel_delta stop_pc",
        rows,
    )
    table("linked.csv", "arch case address bytes symbol", symbols)
    print("pre-dispatch checks", len(rows))


if __name__ == "__main__":
    assert __debug__
    check()
