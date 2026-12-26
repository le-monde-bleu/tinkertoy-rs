"""Build the downstream task graph and check every scheduling round."""

import gzip, json, sys, subprocess as sp, shutil, os
from pathlib import Path as P

sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs
from boot import board, sha

assert __debug__
out = P("results/open-assembly/n18")
out.mkdir(exist_ok=True, parents=True)
source = P("examples/n17/station")
cases = {
    "single": 1,
    "pair": 2,
    "triple": 3,
    "four": 4,
    "default": 6,
    "reverse": 6,
    "uniform": 6,
    "eight": 8,
}
reject = {
    "bad-stack": "size(i) % 16 == 0",
    "bad-mask": "invalid caller mask",
    "bad-target": "invalid wake target",
    "bad-entry": "invalid task entry",
    "bad-main": "main must start ready",
    "too-large": "reserve 2K for MSP",
}
wide = {"nine": 9, "ten": 10, "seventeen": 17, "sixtyfive": 65, "wide": 257}
errors = {
    "bad-irq": "invalid interrupt route",
    "bad-list": "invalid caller list",
    "bad-overlap": "invalid wake target",
    "bad-range": "invalid wake target",
}
reject.update(errors)
timed = {
    "irq": list(range(8, 0, -1)),
    "five": [3, 1, 4, 2],
    "seven": [5, 6, 3, 1, 4, 2],
}


def order(n, case):
    if case in timed:
        return timed[case]
    return list(range(1, n)) if case == "reverse" else list(range(n - 1, 0, -1))


def expected(n, case):
    if case in wide:
        return bytes([165, 165])
    if case in timed:
        return bytes(timed[case] + [238])
    return bytes([112 + n] + [v for i in range(1, 33) for v in order(n, case) + [i]])


def loads(f):
    with f.open("rb") as stream:
        return [
            [s["p_vaddr"], s["p_filesz"], s["p_memsz"]]
            for s in board.ELFFile(stream).iter_segments()
            if s["p_type"] == "PT_LOAD"
        ]


def run(a, case, project=source):
    if case in wide or case in errors:
        project = P("examples/n18/station")
    target = obs.targets[a]
    work = P("target") / ("n18-" + a + "-" + case)
    work.mkdir(parents=True, exist_ok=True)
    output = P("target/n18-cargo") / a
    cmd = [
        "cargo",
        "build",
        "--release",
        "--frozen",
        "--target",
        target,
        "--target-dir",
        str(output.resolve()),
    ]
    if case not in ("default", "nine"):
        cmd += ["--features", case]
    p = sp.run(
        cmd,
        cwd=project,
        capture_output=True,
        text=True,
        errors="replace",
        env=os.environ | {"CARGO_NET_OFFLINE": "true", "CARGO_INCREMENTAL": "0"},
    )
    (work / "log").write_text(p.stderr)
    if case in reject:
        assert p.returncode == 101 and reject[case] in p.stderr, p.stderr[-1200:]
        return dict(exit=p.returncode, reason=reject[case])
    assert p.returncode == 0, p.stderr[-1200:]
    f = work / "monitor.elf"
    shutil.copyfile(output / target / "release/station", f)
    n = len(timed[case]) + 1 if case in timed else (wide | cases)[case]
    sizes = (
        [768] * n
        if case == "uniform"
        else [1024] + [512 + 64 * (i % 3) for i in range(1, n)]
    )
    if case in timed:
        sizes = [1024] + [640] * (n - 1)
    if case in wide or case == "irq":
        sizes = [640] + [512] * (n - 1)
    probe = None
    with f.open("rb") as file:
        e = board.ELFFile(file)
        sections = {s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2}
        names = {s.name: s for s in e.get_section_by_name(".symtab").iter_symbols()}
        assert not any(
            s.startswith(
                ("__rust_alloc", "__rust_dealloc", "__rust_realloc", "__rg_alloc")
            )
            for s in names
        )
        if a == "arm":
            assert sections[".stacks"] == sum(sizes) + 16 * n
            start = e.get_section_by_name(".stacks")["sh_addr"]
            slots = {}
            for i, size in enumerate(sizes):
                slots[str(i)] = [start + 16, size]
                start += 16 + size
            slots["irq"] = [0x20001800, 2048]
            text = e.get_section_by_name(".text")
            code = text.data()
            (save,) = [
                text["sh_addr"] + i
                for i in range(0, len(code) - 3, 2)
                if code[i : i + 4] == bytes.fromhex("20e9f00f")
            ]
            meta = dict(
                stacks=slots,
                save=save,
                system="rust",
                role="pipeline",
                sha256=sha(f),
                icount="shift=3,sleep=off",
            )
            probe = obs.at.Trace(work, meta)
        else:
            (stacks,) = [s for name, s in names.items() if "machine6STACKS" in name]
            assert stacks["st_size"] == sum(sizes)
    with (
        board.device(work.name, "monitor", probe=probe)
        if a == "arm"
        else board.pc("pipeline", f)
    ) as sock:
        sock.settimeout(35)
        data = board.receive(sock, expected(n, case))
    record = dict(exit=0, sha=sha(f), serial=data.hex(), sections=sections, stack=sizes)
    if a == "ia32":
        record["loads"] = loads(f)
    if probe:
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        causes = []
        seq = obs.sequence(meta, raw, causes)
        if case in timed:
            assert seq == [0] + [x for i in timed[case] for x in (i, 0)], seq
            assert causes == [15, 11] * (n - 1), causes
        else:
            assert seq == (
                [0] + (order(n, case) + [0]) * (2 if case in wide else 32)
                if n > 1
                else [0]
            ), seq[:15]
        record.update(meta=meta, active=obs.ar.replay(meta, raw), sequence=seq)
        (out / (a + "-" + case + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    return record


if __name__ == "__main__":
    a = sys.argv[1]
    for case in sys.argv[2:] or list(cases) + [
        k for k, n in wide.items() if a == "ia32" or n <= 10
    ] + [k for k in reject if a == "arm" or k != "too-large"]:
        r = run(a, case)
        (out / f"{a}-{case}.json").write_text(
            json.dumps(r, indent=2) + "\n", newline="\n"
        )
        print(a, case, r.get("reason", r.get("sections")), flush=True)
