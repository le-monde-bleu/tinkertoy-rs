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
    image = Path("target/frames44") / case / arch / "lifecycle.elf"
    if case == "irq":
        image = Path("results/paper/r35/regression/model/heap") / arch / "lifecycle.elf"
    kill = case == "kill"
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

    def invoke(name, arg=0, number=0, halt=False):
        start = symbols[name]
        if arm:
            cpu.reg_write(a.UC_ARM_REG_SP, 0x20002000)
            cpu.reg_write(a.UC_ARM_REG_LR, end + 1)
            cpu.reg_write(a.UC_ARM_REG_R0, arg)
            cpu.reg_write(a.UC_ARM_REG_R1, number)
        else:
            cpu.reg_write(x.UC_X86_REG_ESP, 0x1EFFFC)
            cpu.mem_write(0x1EFFFC, word(end) + word(arg) + word(number))
        stops = []
        if halt:

            def trap(c, addr, size, _):
                if (
                    arm
                    and c.mem_read(addr, 4) == bytes.fromhex("10bffde7")
                    or not arm
                    and c.mem_read(addr, 1) == b"\xf4"
                ):
                    stops.append(addr)
                    c.emu_stop()

            hook = cpu.hook_add(u.UC_HOOK_CODE, trap)
            cpu.ctl_flush_tb()
        cpu.emu_start(start | int(arm), end, count=100000)
        if halt:
            cpu.hook_del(hook)
            assert stops and cpu.reg_read(pc) != end
            return
        assert cpu.reg_read(pc) == end, (name, hex(cpu.reg_read(pc)))
        return cpu.reg_read(ret)

    parent = invoke("boot" if arm else "setup") - 128
    if case == "irq":
        gate = symbol("8DISPATCH")
        busy = symbol("4BUSY")
        state = symbol("7machine5STATE")
        assert cpu.mem_read(gate, 1) == bytes([2])
        flags = a.UC_ARM_REG_PRIMASK if arm else x.UC_X86_REG_EFLAGS

        def masked():
            v = cpu.reg_read(flags)
            return bool(v & 1) if arm else not bool(v & 512)

        def mask(b):
            cpu.reg_write(flags, int(b) if arm else (2 if b else 514))

        masks = []
        for old in (True, False):
            for nested in (True, False):
                mask(old)
                cpu.mem_write(busy, bytes([int(nested)]))
                observed = []

                def touched(*args):
                    observed.append(masked())

                handle = cpu.hook_add(
                    u.UC_HOOK_MEM_READ | u.UC_HOOK_MEM_WRITE,
                    touched,
                    begin=busy,
                    end=busy,
                )
                value = invoke("kmalloc", 8)
                cpu.hook_del(handle)
                assert (
                    masked() == old
                    and observed
                    and all(observed)
                    and bool(value) != nested
                ), (old, nested, observed, value)
                masks.append(
                    dict(
                        masked=old,
                        nested=nested,
                        accesses=len(observed),
                        restored=masked() == old,
                    )
                )
        denied = []
        for reason in ("duplicate-init", "reentry", "invalid-vector"):
            cpu.mem_write(gate, bytes([3 if reason == "reentry" else 2]))
            mask(False)
            accesses = []

            def note(c, k, addr, *args):
                accesses.append(addr)

            handle = cpu.hook_add(
                u.UC_HOOK_MEM_READ | u.UC_HOOK_MEM_WRITE,
                note,
                begin=state,
                end=state + 283,
            )
            if reason == "duplicate-init":
                invoke("boot" if arm else "setup", halt=True)
            else:
                invoke(
                    "handle" if arm else "route",
                    parent,
                    2 if reason == "invalid-vector" else (22 if arm else 36),
                    halt=True,
                )
            cpu.hook_del(handle)
            assert not accesses and masked(), (arch, reason, accesses, masked())
            denied.append(reason)
        # Direct exception stubs. No pretense of simulating hardware stacking.
        prefixes = []
        for name in ("fault", "switch") if arm else ("stub2", "enter"):
            spreg = a.UC_ARM_REG_SP if arm else x.UC_X86_REG_ESP
            initial = 0x20001F00 if arm else symbols["kernel_top"] - 256
            cpu.reg_write(spreg, initial)
            if arm:
                cpu.reg_write(a.UC_ARM_REG_LR, 0xFFFFFFF1)
            writes = []
            h = cpu.hook_add(
                u.UC_HOOK_MEM_WRITE, lambda c, k, addr, *args: writes.append(addr)
            )
            cpu.ctl_flush_tb()
            cpu.emu_start(symbols[name] | int(arm), end, count=20)
            cpu.hook_del(h)
            assert cpu.reg_read(spreg) == initial and not writes
            if arm:
                assert cpu.reg_read(pc) == symbols["fault"] & ~1
            else:
                assert cpu.mem_read(cpu.reg_read(pc) - 1, 1) == bytes([244])
            prefixes.append(name)
        return dict(
            arch=arch,
            sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
            masks=masks,
            denied=denied,
            prefixes=prefixes,
        )
    size = 1024 if arm else 4096
    child = parent + (2 if kill else 1) * (size + (16 if arm else 0))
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
    retiring = symbol("6retire") & ~int(arm)
    spawning = symbol("5spawn") & ~int(arm)
    returning = [None]

    def instruction(c, addr, length, _):
        if addr == spawning:
            events.append(["spawn", hex(addr)])
        if addr == retiring:
            events.append(["retire", hex(addr)])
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
    h = cpu.hook_add(u.UC_HOOK_BLOCK, instruction)
    m = cpu.hook_add(
        u.UC_HOOK_MEM_READ | u.UC_HOOK_MEM_WRITE,
        access,
        begin=lo,
        end=lo + size - 1,
    )
    cpu.ctl_flush_tb()

    def result():
        return int.from_bytes(cpu.mem_read(parent + reply, 4), "little")

    # Reject an invalid initializer; it must restore capacity without writing the child slot.
    assert service(parent, 8, 0) == parent and result() == 0xFFFFFFFF
    assert not any(v[0] in ("read", "write") for v in events)

    def memory():
        return [v for v in events if v[0] in ("read", "write")]

    runs = []
    for i in range(6):
        events.clear()
        assert service(parent, 8, entry) == child + 128
        assert (
            events[0][0] == "spawn" and memory() and memory()[0][0] == "write"
        ), events[:2]
        assert not any(v[0] in ("free", "retire") for v in events)
        first = memory()[0]
        initialization = events.copy()
        events.clear()
        if kill:
            if i % 2 == 0:
                assert service(child, 16) == parent
                assert service(parent, 2) == parent and result() == 0xFFFFFFFF
                assert service(parent, 11) == parent and result() == 0
                assert service(parent, 18) == parent and result() == 1
                assert cpu.mem_read(child + reply, 4) == word(37)
                assert memory()[-1][0] == "write" and memory()[-1][2] == hex(
                    child + reply
                )
            else:
                assert service(child, 10) == parent
            prior = memory()
            assert service(parent, 18) == parent and result() == 0
            assert memory() == prior
            events.append(["blocked"])
        elif i % 2:
            # Lower the blocked child to the parent level before waking it.
            assert service(child, 10) == parent
            assert service(parent, 14) == parent
            resumed = service(parent, 11)
            assert result() == 1
            if resumed == parent:
                resumed = service(parent, 9)
            assert resumed == child
            # Replay actual interrupt vector numbers, with no device attached.
            assert (
                invoke("handle" if arm else "route", child, 22 if arm else 36) == child
            )
            events.append(["receive-continue"])
            for tick in range(1, 3):
                resumed = invoke("handle" if arm else "route", child, 15 if arm else 32)
                events.append(
                    ["clock", tick, "parent" if resumed == parent else "child"]
                )
                if resumed == parent:
                    break
            assert resumed == parent
            assert tick == 2
            events.append(["preempted"])
            assert service(parent, 9) == child
        assert service(parent if kill else child, 2) == parent
        if kill:
            assert result() == 0
        assert [v[0] for v in events[-3:]] == ["retire", "free", "returned"], events
        assert memory()
        last = memory()[-1]
        stop = len(events)
        assert service(parent, 13) == parent and result() == i + 1
        if kill:
            assert service(parent, 18) == parent and result() == 0
        assert len(events) == stop
        runs.append(
            dict(
                cycle=i,
                initialization=initialization,
                first=first,
                last=last,
                trace=events.copy(),
                post_free=len(events) - stop,
            )
        )
    return dict(
        boot=json.loads(image.with_name("trace.json").read_bytes()),
        manifest=image.with_name("system.toml").read_text(),
        arch=arch,
        case=case,
        slot=2 if kill else 1,
        span=[hex(lo), hex(lo + size)],
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        runs=runs,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    rows = []
    for mode in ["terminate", "kill"]:
        for arch in ["arm", "ia32"]:
            rows.append(replay(arch, mode))
            print(arch, mode, "PASS", flush=True)
    out = Path("../../results/foundation/r44")
    out.mkdir(parents=True, exist_ok=True)
    (out / "interrupts.json").write_text(
        json.dumps([replay(arch, "irq") for arch in ("arm", "ia32")], indent=2) + "\n",
        newline="\n",
    )
    (out / "frames.json").write_text(
        json.dumps({"unicorn": u.__version__, "images": rows}, indent=2) + "\n",
        newline="\n",
    )
