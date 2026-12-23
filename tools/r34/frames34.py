"""Replay real Lifecycle ELF handlers with synthetic saved frames. No device model."""

import sys, struct, hashlib, json
from pathlib import Path

sys.path.insert(0, ".emu")
import unicorn as u
from unicorn import arm_const as a, x86_const as x
from elftools.elf.elffile import ELFFile


def word(n):
    return struct.pack("<I", n)


def replay(arch, case):
    image = Path("results/paper/r34/comparison") / arch / case / "lifecycle.elf"
    kill = case.startswith("kill/")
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
            events.append(["free", hex(addr)])
        elif addr == returning[0]:
            events.append(["returned", hex(addr)])
            returning[0] = None

    def access(c, kind, addr, n, value, _):
        if lo <= addr < lo + size:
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
    h = cpu.hook_add(u.UC_HOOK_CODE, instruction)
    m = cpu.hook_add(
        u.UC_HOOK_MEM_READ | u.UC_HOOK_MEM_WRITE,
        access,
        begin=lo,
        end=lo + size - 1,
    )
    for i in range(6):
        actual = service(parent, 8, entry)
        assert actual == child + 128, (
            hex(actual),
            hex(parent),
            hex(child),
            hex(entry),
            cpu.mem_read(parent + reply, 8).hex(),
        )
        events.clear()
        if kill:
            assert service(child, 10) == parent
            events.append(["blocked"])
        resumed = service(parent if kill else child, 2)
        if kill:
            assert cpu.mem_read(parent + reply, 4) == word(0)
        assert resumed == parent and [e[0] for e in events[-2:]] == [
            "free",
            "returned",
        ], events
        assert sum(e[0] == "free" for e in events) == 1
        accesses = [e for e in events if e[0] in ("read", "write")]
        assert accesses and (not kill or events[-3] == ["blocked"]), events
        runs.append(
            dict(
                frame_accesses=accesses,
                last_access=accesses[-1],
                release=events[-2:],
                resume=hex(resumed),
                blocked=kill,
            )
        )
    return dict(
        stage=34,
        case=case,
        arch=arch,
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        child_stack=[hex(lo), hex(lo + size)],
        sp=hex(child),
        events=runs,
    )


def check(record):
    root = Path("results/paper/r34")
    files = sorted((root / "comparison").glob("*/*/*/lifecycle.elf"))
    assert len(files) == 48, len(files)
    rows = []
    for f in files:
        row = replay(f.parents[2].name, f.parents[1].name + "/" + f.parent.name)
        rows.append(row)
        print(row["case"], row["arch"], row["events"][0]["last_access"][:4], flush=True)
    # An independent known failing historical control checks sensitivity.
    sys.path.insert(0, "tools/r30")
    from frames import replay as previous

    history = [previous(stage, arch) for stage in (28, 30) for arch in ("arm", "ia32")]
    assert all(len(x["events"]) == 6 for x in history)
    data = dict(unicorn=u.__version__, runs=rows, historical=history)
    path = root / "frames.json"
    if record:
        path.write_text(json.dumps(data, indent=2) + "\n", newline="\n")
    assert json.loads(path.read_bytes()) == data


if __name__ == "__main__":
    assert __debug__
    check("--record" in sys.argv)
