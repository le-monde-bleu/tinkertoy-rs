"""Compare identical SysTick windows and enforce the R9 memory limits."""

import io, json, sys, statistics, zipfile
import re, hashlib
import capstone as cs
import run
from report import binary, ELFFile, RECORD, replay
from perf import episodes

OLD = run.OUT
OUT = run.ROOT / "results/2026-12-19-tick"


def measure(z, role, i, sha):
    path = f"{role}/{i}/"
    raw = z.read(path + "changes.bin")
    meta = json.loads(z.read(path + "meta.json"))
    assert sha == meta["sha256"] and len(z.read(path + "end.ram")) == 8192
    r = replay(meta, raw)
    top = sum(meta["stacks"]["irq"])
    peak = 0
    ticks = []
    start = None
    for seq, _, _, _, msp, _, x in RECORD.iter_unpack(raw[:-8]):
        if seq < r["first"]:
            if top - 2048 <= msp <= top:
                peak = max(peak, top - msp)
            continue
        if x == 15 and start is None:
            start = seq
        elif x != 15 and start is not None:
            ticks.append(seq - start)
            start = None
    row = dict(
        boot=peak,
        kernel=r["kernel"],
        user=r["user"],
        joint=r["joint"],
        instructions=meta["instructions"],
    )
    if role == "monitor":
        ep = episodes(z, role, i)
        assert len(ticks) == ep["tick_n"] and len(ticks) >= 15000
        slow = [j for j, v in enumerate(ticks, 1) if v != ep["tick_median"]]
        assert slow == list(range(5000, len(ticks) + 1, 5000)), slow
        row.update(
            ep,
            posts=slow,
            window=sum(ticks[:15000]),
            post_lengths=[ticks[j - 1] for j in slow],
        )
    return row


def compare():
    result = {}
    for arch in ["arm", "pc"]:
        for stage in ["R0", "R9", "tick"] if arch == "arm" else ["R9", "tick"]:
            archive = OUT if stage == "tick" else OLD
            with zipfile.ZipFile(archive / f"{stage}-{arch}.zip") as z:
                assert z.testzip() is None
                if stage == "tick":
                    assert json.loads(z.read("unsafe.json"))[1:] == [58, 63, 103]
                if arch == "pc":
                    assert b"PASS" in z.read("ia32.txt") and b"0 failed" in z.read(
                        "tests.txt"
                    )
                roles = sorted(n[:-4] for n in z.namelist() if n.endswith(".elf"))
                assert len(roles) == (4 if arch == "arm" else 7)
                for role in roles:
                    if stage == "R0" and role != "monitor":
                        continue
                    data = z.read(role + ".elf")
                    stats, _ = binary(data)
                    key = arch + "/" + role
                    group = result.setdefault(key, {})
                    group[stage] = stats
                    if arch == "arm":
                        rows = [measure(z, role, i, stats["sha256"]) for i in range(3)]
                        stats["trials"] = rows
                        for k in ["boot", "kernel", "user", "joint"]:
                            stats[k] = max(r[k] for r in rows)
                        if role == "monitor":
                            print(
                                stage,
                                *(
                                    statistics.median(r[k] for r in rows)
                                    for k in [
                                        "tick_median",
                                        "tick_p95",
                                        "tick_max",
                                        "window",
                                        "instructions",
                                    ]
                                ),
                            )
                            if stage == "tick":
                                assert all(
                                    r["tick_p95"] <= 47
                                    and r["tick_max"] <= 150
                                    and r["window"]
                                    <= group["R0"]["trials"][0]["window"]
                                    for r in rows
                                )
                                section = ELFFile(io.BytesIO(data)).get_section_by_name(
                                    ".text"
                                )
                                dis = cs.Cs(
                                    cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS
                                )
                                stats["common_path"] = []
                                for a, b in [(0xFCC, 0xFE0), (0x104A, 0x1056)]:
                                    base = section["sh_addr"]
                                    stats["common_path"].extend(
                                        f"{pc:#x} {op} {args}"
                                        for pc, _, op, args in dis.disasm_lite(
                                            section.data()[a - base : b - base], a
                                        )
                                    )
                    if arch == "pc":
                        elf = ELFFile(io.BytesIO(data))
                        stats["load"] = []
                        for seg in elf.iter_segments():
                            if seg["p_type"] == "PT_LOAD":
                                normalized = re.sub(
                                    rb"(?<=\\target\\)r[a-z0-9_]{8}(?=\\)",
                                    b"r00000000",
                                    seg.data(),
                                )
                                stats["load"].append(
                                    [
                                        seg["p_vaddr"],
                                        seg["p_memsz"],
                                        seg["p_flags"],
                                        hashlib.sha256(normalized).hexdigest(),
                                    ]
                                )
                    if stage == "tick":
                        keys = ["rom", "ram_or_loaded", "stacks"]
                        if arch == "arm":
                            keys += ["boot", "kernel", "user", "joint"]
                        for k in keys:
                            assert stats[k] <= group["R9"][k], (
                                key,
                                k,
                                stats[k],
                                group["R9"][k],
                            )
                        if arch == "pc":
                            assert stats["load"] == group["R9"]["load"], key
                        elif key != "arm/monitor":
                            assert stats["sha256"] == group["R9"]["sha256"], key
                        print(key, *(stats[k] for k in keys))
    path = OUT / "summary.json"
    if "--write" in sys.argv:
        path.write_text(json.dumps(result, indent=2) + "\n")
    assert json.loads(path.read_text()) == result


if __name__ == "__main__":
    if "--run" in sys.argv:
        run.OUT = OUT
        for arch in ["arm", "pc"]:
            run.run(arch, [9], tick_revision=True)
            (OUT / f"R9-{arch}.zip").replace(OUT / f"tick-{arch}.zip")
    compare()
