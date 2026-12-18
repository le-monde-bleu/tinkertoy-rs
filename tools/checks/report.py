"""Offline: validate the archived executions and count ELF sections and direct calls."""

import csv, hashlib, io, json, re, statistics, sys
from pathlib import Path
from zipfile import ZipFile
from run import OUT, ROLES
from active_report import RECORD, replay
from measure import ELFFile
import capstone as cs


def binary(data):
    e = ELFFile(io.BytesIO(data))
    arm = e["e_machine"] == "EM_ARM"
    assert arm or e["e_machine"] == "EM_386"
    t = e.get_section_by_name(".text")
    code = t.data()
    start = t["sh_addr"]

    def size(name):
        s = e.get_section_by_name(name)
        return s.data_size if s else 0

    if arm:
        rom = sum(
            s.data_size
            for s in e.iter_sections()
            if s["sh_flags"] & 2 and s["sh_addr"] < 65536
        ) + size(".data")
        ram = sum(
            s.data_size
            for s in e.iter_sections()
            if s["sh_flags"] & 2 and s["sh_addr"] >= 0x20000000 and s.name != ".stacks"
        )

    else:
        seg = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
        rom = sum(s["p_filesz"] for s in seg)
        ram = sum(s["p_memsz"] for s in seg)

    funcs = {
        s["st_value"] & (-2 if arm else -1): (s.name, s["st_size"])
        for s in e.get_section_by_name(".symtab").iter_symbols()
        if s["st_info"]["type"] == "STT_FUNC" and s["st_size"]
    }
    fail = {
        a
        for a, (n, _) in funcs.items()
        if re.search("panic_bounds_check|slice_.*_fail", n)
    }
    dis = (
        cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
        if arm
        else cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
    )
    sites = []
    for a, (n, length) in funcs.items():
        if a in fail or not start <= a < start + len(code):
            continue
        for pc, num, op, arg in dis.disasm_lite(
            code[a - start : a - start + length], a
        ):
            if not (op.startswith("b") if arm else op.startswith(("j", "call"))):
                continue
            if re.fullmatch("#?0x[0-9a-f]+", arg) and int(arg.lstrip("#"), 16) in fail:
                sites.append([hex(pc), n, num, op, arg])
    return (
        dict(
            rom=rom,
            ram_or_loaded=ram,
            text=len(code),
            rodata=size(".rodata"),
            data=size(".data"),
            bss=size(".bss"),
            stacks=size(".stacks"),
            sites=len(sites),
            branch_bytes=sum(x[2] for x in sites),
            failure_bytes=sum(funcs[a][1] for a in fail),
            sha256=hashlib.sha256(data).hexdigest(),
        ),
        sites,
    )


def sample(z, role, i, sha):
    path = f"{role}/{i}/"
    m = json.loads(z.read(path + "meta.json"))
    assert (
        m["role"] == role
        and m["sha256"] == sha
        and len(z.read(path + "end.ram")) == 8192
    )
    raw = z.read(path + "changes.bin")
    r = replay(m, raw)
    # A register transition at sequence n is observed before instruction n.
    prev = None
    svc = irq = 0
    for seq, _, _, _, _, _, x in RECORD.iter_unpack(raw[:-8]):
        if prev and prev[0] >= r["first"]:
            if prev[1] == 11:
                svc += seq - prev[0]
            if prev[1] == 22:
                irq += seq - prev[0]
        prev = (seq, x)
    if prev[0] >= r["first"]:
        tail = m["instructions"] + 1 - prev[0]
        if prev[1] == 11:
            svc += tail
        if prev[1] == 22:
            irq += tail
    return dict(
        kernel=r["kernel"],
        user=r["user"],
        joint=r["joint"],
        instructions=m["instructions"],
        svc=svc,
        irq=irq,
        svc_entries=r["exception_entries"]["11"],
    )


def main():
    lines = []
    sites = {}
    trials = []
    audit = {}
    for stage in ["0", "1", "2", "2b", "3", "4", "5", "6", "7", "7b", "8", "8b", "9"]:
        for arch in ["arm"] if stage == "8b" else ["arm", "pc"]:
            path = OUT / f"R{stage}-{arch}.zip"
            if not path.exists() and "--partial" in sys.argv:
                continue
            with ZipFile(path) as z:
                assert z.testzip() is None
                totals = json.loads(z.read("unsafe.json"))
                assert totals[1:] == [58, 63, 103]
                assert audit.setdefault(stage, totals) == totals
                roles = sorted(Path(n).stem for n in z.namelist() if n.endswith(".elf"))
                if arch == "pc":
                    assert roles == sorted(ROLES[0] + ["dynamic", "retained", "kernel"])
                    assert b"PASS" in z.read("ia32.txt") and b"0 failed" in z.read(
                        "tests.txt"
                    )
                    assert json.loads(z.read("policies.json")) == json.loads(
                        Path("results/2026-12-18-opt/policies.json").read_text()
                    )
                else:
                    assert roles == sorted(ROLES[int(stage[0])])
                for role in roles:
                    key = dict(stage="R" + stage, arch=arch, role=role)
                    stats, where = binary(z.read(role + ".elf"))
                    sites["/".join(key.values())] = where
                    if arch == "arm":
                        runs = [
                            sample(z, role, i, stats["sha256"])
                            for i in range(3 if stage in ("0", "9", "8b") else 1)
                        ]
                        trials.extend(
                            dict(**key, boot=i + 1, **r) for i, r in enumerate(runs)
                        )
                        for field in runs[0]:
                            agg = (
                                max
                                if field in ("kernel", "user", "joint")
                                else statistics.median
                            )
                            stats[field] = agg(r[field] for r in runs)
                    lines.append(dict(**key, **stats))
                    print(
                        stage,
                        arch,
                        role,
                        stats["rom"],
                        stats["ram_or_loaded"],
                        stats["sites"],
                        stats.get("kernel", ""),
                        stats.get("user", ""),
                        stats.get("svc", ""),
                    )
    if "--partial" in sys.argv:
        return
    reference = {(r["arch"], r["role"]): r for r in lines if r["stage"] == "R0"}
    apps = json.loads((OUT / "applications.json").read_text())["rust"]
    for r in lines:
        if r["stage"] != "R9":
            continue
        old = reference[r["arch"], r["role"]]
        assert r["rom"] <= old["rom"] and r["ram_or_loaded"] <= old["ram_or_loaded"], r
        assert r["sites"] <= old["sites"], r
        if r["arch"] == "arm":
            assert r["kernel"] <= old["kernel"] and r["user"] <= old["user"], r
            if r["role"] in apps:
                row = apps[r["role"]]
                assert (row["sha256"], row["flash"], row["static_ram"]) == (
                    r["sha256"],
                    r["rom"],
                    r["ram_or_loaded"],
                )
    for name, rows in [
        ("sizes", lines),
        ("trials", trials),
        (
            "unsafe",
            [
                dict(stage="R" + k, sloc=t[0], keywords=t[1], blocks=t[2], covered=t[3])
                for k, t in audit.items()
            ],
        ),
    ]:
        stream = io.StringIO()
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        check(name + ".csv", stream.getvalue())
    check("sites.json", json.dumps(sites, indent=2) + "\n")


def check(name, text):
    file = OUT / name
    if "--write" in sys.argv:
        file.write_text(text, encoding="utf8", newline="\n")
    assert file.read_text(encoding="utf8") == text, file


if __name__ == "__main__":
    main()
