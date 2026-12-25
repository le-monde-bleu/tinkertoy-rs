"""N4 adaptation of tools/r30/frames.py. Replay real Lifecycle ELF handlers with synthetic saved frames. No device model."""

import sys, struct, hashlib, json
from pathlib import Path

sys.path.insert(0, ".emu")
import unicorn as u
from unicorn import arm_const as a, x86_const as x
from elftools.elf.elffile import ELFFile


def word(n):
    return struct.pack("<I", n)


def replay(arch, case):
    image = Path("target/n4") / arch / (case + ".elf")
    kill = case.endswith("-kill")
    arm = arch == "arm"
    if arm:
        cpu = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        for addr, size in [
            (0, 65536),
            (0x20000000, 65536),
            (0x40000000, 65536),
            (0xE000E000, 4096),
        ]:
            cpu.mem_map(addr, size)
        pc, ret, end = a.UC_ARM_REG_PC, a.UC_ARM_REG_R0, 0xF000
    else:
        cpu = u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
        cpu.mem_map(0x100000, 0x100000)
        pc, ret, end = x.UC_X86_REG_EIP, x.UC_X86_REG_EAX, 0x1F0000
    with image.open("rb") as f:
        elf = ELFFile(f)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_filesz"]:
                cpu.mem_write(seg["p_vaddr"], seg.data())
        symbols = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }

    def symbol(key):
        found = [v for name, v in symbols.items() if key in name and v]
        assert len(found) == 1, (key, found, list(symbols)[:12])
        return found[0]

    def invoke(name, arg=0, number=0):
        start = symbols[name]
        if arm:
            cpu.reg_write(a.UC_ARM_REG_SP, 0x20002000)
            cpu.reg_write(a.UC_ARM_REG_LR, end + 1)
            cpu.reg_write(a.UC_ARM_REG_R0, arg)
            cpu.reg_write(a.UC_ARM_REG_R1, number)
        else:
            cpu.reg_write(x.UC_X86_REG_ESP, 0x1EFFFC)
            cpu.mem_write(0x1EFFFC, word(end) + word(arg) + word(number))
        cpu.emu_start(start | int(arm), end, count=100000)
        assert cpu.reg_read(pc) == end, (name, hex(cpu.reg_read(pc)))
        return cpu.reg_read(ret)

    parent = invoke("boot" if arm else "setup") - 128
    size = 1024 if arm else 4096
    child = parent + size + (16 if arm else 0)
    lo = child + 128 + (64 if arm else 48) - size
    reply = 32 if arm else 28

    def service(sp, code, arg=0):
        cpu.mem_write(sp + reply, word(code))
        cpu.mem_write(sp + (36 if arm else 20), word(sp + (80 if arm else 88)))
        cpu.mem_write(sp + 80, word(sp + 88))
        cpu.mem_write(sp + 88, word(arg) + bytes(8))
        return invoke("handle" if arm else "route", sp, 11 if arm else 255)

    events = []
    target = symbol("4free") & ~int(arm)
    returning = [None]

    def instruction(c, addr, length, _):
        if addr == target:
            returning[0] = (
                (c.reg_read(a.UC_ARM_REG_LR) & ~1)
                if arm
                else int.from_bytes(
                    c.mem_read(c.reg_read(x.UC_X86_REG_ESP), 4), "little"
                )
            )
            kernel_sp = c.reg_read(a.UC_ARM_REG_SP if arm else x.UC_X86_REG_ESP)
            assert not lo <= kernel_sp < lo + size
            events.append(["free", hex(addr), hex(kernel_sp)])
        elif addr == returning[0]:
            events.append(["returned", hex(addr)])
            returning[0] = None

    def access(c, kind, addr, n, value, _):
        if events and any(e[0] == "returned" for e in events):
            events.append(
                [
                    "write" if kind == u.UC_MEM_WRITE else "read",
                    hex(c.reg_read(pc)),
                    hex(addr),
                    n,
                    value,
                ]
            )

    entry = symbol("5child") | int(arm)
    runs = []
    for i in range(6):
        actual = service(parent, 8, entry)
        assert actual == child + 128, (
            hex(actual),
            hex(parent),
            hex(child),
            hex(entry),
            cpu.mem_read(parent + reply, 8).hex(),
        )
        # A real child service return precedes retirement in either path.
        last = 10 if kill else 15
        assert service(child, last) == (parent if kill else child)
        assert cpu.mem_read(child + reply, 4) == word(0)
        response = []

        def observe(c, kind, addr, n, value, _):
            for who, sp in (("child", child), ("parent", parent)):
                if addr == sp + reply:
                    response.append((who, value))

        w = cpu.hook_add(u.UC_HOOK_MEM_WRITE, observe)
        events.clear()
        h = cpu.hook_add(u.UC_HOOK_CODE, instruction)
        m = cpu.hook_add(
            u.UC_HOOK_MEM_READ | u.UC_HOOK_MEM_WRITE,
            access,
            begin=lo,
            end=lo + size - 1,
        )
        resumed = service(parent if kill else child, 2)
        if kill:
            assert cpu.mem_read(parent + reply, 4) == word(0)
        cpu.hook_del(w)
        cpu.hook_del(m)
        cpu.hook_del(h)
        assert resumed == parent and [v[0] for v in events[:2]] == [
            "free",
            "returned",
        ], events
        assert len(events) == 2, events
        assert response == ([("parent", 0)] if kill else []), response
        runs.append(
            dict(
                instance=i + 1,
                last_child_reply=last,
                exit_caller="parent" if kill else "child",
                release=events.copy(),
                exit_replies=response.copy(),
                resumed=hex(resumed),
            )
        )
    return dict(
        case=case,
        arch=arch,
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        child_stack=[hex(lo), hex(lo + size)],
        saved_frame=hex(child),
        events=runs,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    cases = [
        q + "-" + b + x
        for q in ("lazy", "linked")
        for b in ("free_list", "buddy")
        for x in ("", "-kill")
    ]
    records = [replay(a, k) for a in ("arm", "ia32") for k in cases]
    Path("target/n4/frames.json").write_text(
        json.dumps(records, indent=2) + "\n", newline="\n"
    )
    print(len(records), "images, 6 incarnations each")
