"""Recompute size and active stack data for all three generations."""

import io
import struct
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from active_report import RECORD, replay
from measure import ELFFile, report
from safety_report import digest, pc, read, uart_trials

old, safe, opt = [
    Path("results/2026-12-18-" + d) for d in ("acceptance", "safe", "opt")
]


def trace(folder, task):
    if folder == old:
        with ZipFile(folder / "active-final/execution.zip") as z:
            for i in range(1, 4):
                meta = json.loads(z.read(f"{task}/{i}.json"))
                raw = bytearray(z.read(f"{task}/{i}.bin"))
                seq = 0
                for offset in range(0, len(raw) - 8, RECORD.size):
                    seq += struct.unpack_from("<Q", raw, offset)[0]
                    struct.pack_into("<Q", raw, offset, seq)
                assert digest(raw) == meta["trace_sha256"]
                yield meta, raw
    else:
        with ZipFile(folder / "trace.zip") as z:
            for boot in json.loads(z.read("selection.json"))[task]:
                p = f"{boot}/{task}/"
                yield json.loads(z.read(p + "meta.json")), z.read(p + "changes.bin")


def depth(meta, raw, funcs):
    top = sum(meta["stacks"]["irq"])
    peak = 0
    path = []
    started = False
    for seq, prev, _, sp, msp, psp, x in RECORD.iter_unpack(raw[:-8]):
        if not x and sp == psp and psp:
            started = True
        if started and top - msp > peak:
            peak = top - msp
            fn = next(n for a, b, n in funcs if a <= prev < b)
            path.append([hex(prev), fn, x, peak])
    return path


def arm(folder, role):
    task = "rust-" + role
    apps = folder / ("accept-apps" if folder == old else "apps")
    image = apps / (task + ".elf")
    stats = read(apps / "apps.json")["rust"][role]
    observed = report(image)
    with image.open("rb") as f:
        e = ELFFile(f)
        data = e.get_section_by_name(".data")
        observed["flash"] += data.data_size if data else 0
        funcs = []
        for s in e.get_section_by_name(".symtab").iter_symbols():
            if s["st_info"]["type"] == "STT_FUNC":
                a = s["st_value"] & ~1
                funcs.append((a, a + s["st_size"], s.name))
        if role == "gateway":
            stats["assert_text"] = []
            text = e.get_section_by_name(".text")
            for sym in e.get_section_by_name(".symtab").iter_symbols():
                if not sym.name.startswith(".Lanon") or sym["st_size"] == 0:
                    continue
                offset = sym["st_value"] - text["sh_addr"]
                data = text.data()[offset : offset + sym["st_size"]]
                if data.startswith(b"assertion failed:"):
                    stats["assert_text"].append([len(data), data.decode()])
    assert all(stats[k] == v for k, v in observed.items())
    stats["function_bytes"] = sum(b - a for a, b in {(a, b) for a, b, _ in funcs})
    stats["handle"] = next(b - a for a, b, n in funcs if n == "handle")
    trials = []
    for meta, raw in trace(folder, task):
        assert meta["sha256"] == stats["sha256"] == digest(image.read_bytes())
        m = replay(meta, raw)
        trials.append([m["kernel"], m["user"]])
        if role == "actuator":
            path = depth(meta, raw, funcs)
            assert path[-1][-1] == m["kernel"]
            stats.setdefault("first_peak_path", path)
    assert len(trials) == 3 and len(set(map(tuple, trials))) == 1
    stats["active"] = trials
    return stats


def main():
    for cmd in [
        ["tools/unsafe_audit.py", "--opt"],
        ["tools/round12/arm.py", "--offline", "--opt"],
    ]:
        subprocess.run([sys.executable, *cmd], check=True, stdout=subprocess.DEVNULL)
    variants = read(opt / "variants.json")
    results = {"arm": {}, "ia32": {}}
    for role in ("monitor", "actuator", "gateway"):
        rows = [arm(d, role) for d in (old, safe, opt)]
        first, before, after = rows
        assert after["flash"] <= min(first["flash"], before["flash"])
        assert after["static_ram"] == before["static_ram"]
        assert after["active"][0][0] <= min(r["active"][0][0] for r in rows)
        assert after["active"][0][1] == before["active"][0][1]
        if role != "monitor":
            for name, r in zip(("baseline", "both"), (before, after)):
                assert all(variants[name][role][k] == r[k] for k in ("flash", "handle"))
        results["arm"][role] = rows
        print(role, [(r["flash"], r["active"][0]) for r in rows])
    with ZipFile(safe / "pc.zip") as z, ZipFile(opt / "pc.zip") as new:
        assert len(new.namelist()) == 7
        for name in sorted(new.namelist()):
            images = [z.read(stage + "/" + name) for stage in ("before", "after")] + [
                new.read(name)
            ]
            role = Path(name).stem
            sizes = [pc(data) for data in images]
            for k, size in zip(("baseline", "both"), sizes[1:]):
                assert variants[k]["ia32"][role] == size, (role, k, size)
            assert all(c <= min(a, b) for a, b, c in zip(*sizes))
            sections = []
            for data in images:
                e = ELFFile(io.BytesIO(data))
                sections.append(
                    [e.get_section_by_name(k).data_size for k in (".text", ".rodata")]
                )
            results["ia32"][role] = dict(
                load=sizes, text_rodata=sections, sha256=list(map(digest, images))
            )
            print(role, sizes)
    assert read(opt / "policies.json") == read(safe / "policies.json")
    uart_trials.VERSIONS = ("rust",)
    rows = uart_trials.report(opt / "uart")
    assert len(rows) == 20 and all(r["result"] == "pass" for r in rows)
    with ZipFile(opt / "uart/uart.zip") as z:
        for role, data in results["arm"].items():
            assert digest(z.read(f"rust-{role}.elf")) == data[-1]["sha256"]
    output = opt / "comparison.json"
    if "--write" in sys.argv:
        output.write_text(json.dumps(results, indent=2) + "\n")
    assert read(output) == results


if __name__ == "__main__":
    main()
