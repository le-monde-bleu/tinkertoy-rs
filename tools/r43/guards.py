"""Replay the actual prefix, starting immediately after hardware stacking."""

from certificate import *
from publication import observe
import struct, unicorn as u
from unicorn import arm_const as a, x86_const as x


def probe(data, key):
    report = inspect_image(data, key)
    e = ELFFile(io.BytesIO(data))
    sym = {
        s.name: s["st_value"] for s in e.get_section_by_name(".symtab").iter_symbols()
    }
    arm = key.startswith("arm")
    cpu = (
        u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        if arm
        else u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
    )
    if arm:
        cpu.mem_map(0, 65536)
        cpu.mem_map(0x20000000, 65536)
        sp = a.UC_ARM_REG_R0
    else:
        cpu.mem_map(0x100000, 0x100000)
        sp = x.UC_X86_REG_ESP
    for s in e.iter_segments():
        if s["p_type"] == "PT_LOAD" and s["p_filesz"]:
            cpu.mem_write(s["p_vaddr"], s.data())
    entry = sym["tt_check"]
    save = sym["tt_save"]
    stop = (sym["fault"] & ~1) if arm else sym["tt_stop"]
    writes = []
    reached = []

    def instruction(c, pc, length, _):
        if pc == stop or reached:
            if pc == stop:
                reached.append("halt")
            c.emu_stop()
        elif pc == save:
            reached.append("save")

    def write(c, kind, addr, n, value, _):
        writes.append((addr, n))

    cpu.hook_add(u.UC_HOOK_CODE, instruction)
    cpu.hook_add(u.UC_HOOK_MEM_WRITE, write)
    rows = []
    for area in report["areas"]:
        if not area["name"].startswith("task"):
            continue
        base, top = area["low"], area["high"]
        lo, hi = base + 32, top - (32 if arm else 12)
        cpu.mem_write(sym["TT_WINDOW"], struct.pack("<II", lo, hi))
        for label, p, ok in [
            ("inside", lo + 4, True),
            ("exact", lo, True),
            ("short", lo - 4, False),
            ("misaligned", lo + 1, False),
            ("upper", hi, True),
            ("above", hi + 4, False),
            ("jump", lo - 8192, False),
            (
                "other",
                lo + (top - base) * (1 if area["name"] == "task0" else -1),
                False,
            ),
        ]:
            reached.clear()
            writes.clear()
            cpu.reg_write(sp, p)
            cpu.emu_start(entry | int(arm), 0, count=40)
            require(reached == ["save" if ok else "halt"], "wrong guard outcome")
            touched = [q for addr, n in writes for q in range(addr, addr + n)]
            require(
                sorted(touched) == (list(range(p - 32, p)) if ok else []),
                "save footprint",
            )
            rows.append(
                dict(
                    task=area["name"],
                    case=label,
                    sp=p,
                    action=reached[0],
                    bytes=len(touched),
                    first=min(touched, default=None),
                )
            )
    return rows


def reject(fn, reason):
    try:
        fn()
    except ValueError as err:
        require(str(err) == reason, "different rejection: " + str(err))
        return reason
    raise RuntimeError("missing rejection: " + reason)


def exercise(data, key, root):
    r = inspect_image(data, key)
    trials = []
    for area in r["areas"]:
        n = area["required"]
        for limit in (n + 1, n, n - 1):
            out = root / f"{key}-{area['name']}-{limit}.elf"
            budgets = {area["name"]: limit}
            if limit < n:
                reject(lambda: publish(data, key, out, budgets), "stack budget")
                require(not out.exists(), "rejected output exists")
            else:
                publish(data, key, out, budgets)
                require(out.read_bytes() == data, "output changed")
            trials.append(dict(area=area["name"], limit=limit, accepted=out.exists()))
    checks = probe(data, key)
    return dict(
        certificate=r, window=checks, budgets=trials, publication=observe(data, key)
    )


if __name__ == "__main__":
    import tempfile
    from clients import external, boot
    from release import candidate

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key in REVIEW:
            arch, mode = key.split("-")
            dest = root / (key + ".elf")
            data = candidate(key)
            # A changed instruction in the same-size file must never be released.
            position = ELFFile(io.BytesIO(data)).get_section_by_name(".text")[
                "sh_offset"
            ]
            altered = (
                data[:position] + bytes([data[position] ^ 1]) + data[position + 1 :]
            )
            reject(lambda: publish(altered, key, dest), "unreviewed ELF")
            require(not dest.exists(), "rejected output exists")
            publish(data, key, dest)
            row = exercise(dest.read_bytes(), key, root)
            row["trace"] = boot(arch, dest).decode()
            expected = {
                "event": "SAMPLE ALARM",
                "fifo": "A1 A2 B1 B2 B3",
                "priority": "A1 B1 B2 B3 A2",
            }.get(mode, "A1 B1 A2 B2 B3")
            require(
                row["trace"] == (expected + " DONE").replace(" ", "\n") + "\n", "serial"
            )
            rows.append(row)
            print(key, "PASS", flush=True)
    failures = [
        reject(
            lambda: bound({"a": (8, ["b"]), "b": (4, ["a"])}, "a", 4), "recursive edge"
        ),
        reject(lambda: bound({"a": (8, ["unknown"])}, "a", 4), "unknown target"),
    ]
    for arch, mode, raw in [
        (cs.CS_ARCH_X86, cs.CS_MODE_32, "29c4"),
        (cs.CS_ARCH_ARM, cs.CS_MODE_THUMB, "ad eb 00 0d"),
    ]:
        decoder = cs.Cs(arch, mode)
        decoder.detail = True
        ins = next(decoder.disasm(bytes.fromhex(raw), 0))
        failures.append(
            reject(lambda: allocation(ins, arch == cs.CS_ARCH_ARM), "dynamic stack")
        )
    (external.OUT / "certificates.json").write_text(
        json.dumps(
            dict(
                capstone=cs.__version__,
                unicorn=u.__version__,
                images=rows,
                negative=failures,
            ),
            indent=2,
        )
        + "\n",
        newline="\n",
    )
