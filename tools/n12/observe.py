"""Test transport names monitor/pipeline select emulators only."""

from pathlib import Path as P
import os
import json, sys, shutil, gzip, socket, subprocess as sp
from contextlib import contextmanager

sys.path.insert(0, "tools/n10")
from boot import sha, board, measure
import active_trace as at, active_report as ar

assert __debug__
out = P(os.getenv("TT_REPLAY_OUT", "results/open-assembly/n12-opt"))
targets = {"arm": "thumbv7m-none-eabi", "ia32": "i686-unknown-linux-gnu"}
levels = [29, 28, 30, 29, 31, 29]


def history(values, stats):
    result = [["", "73"]]
    previous = 30
    for i, v in enumerate(values, 1):
        serial = i & 255
        alarm = 0xA1 if previous >= 30 > v else 0xA0
        previous = v
        result.append(
            [
                bytes([v]).hex(),
                bytes([alarm, serial] + ([serial] if stats else [])).hex(),
            ]
        )
    return result


def sequence(meta, raw, causes=None):
    tasks = [v for k, v in meta["stacks"].items() if k != "irq"]
    exc = 0
    prev = None
    seq = []
    for _, _, _, sp, _, psp, x in ar.RECORD.iter_unpack(memoryview(raw)[:-8]):
        if x:
            exc = x
        if x or sp != psp:
            continue
        task = next((i for i, (lo, n) in enumerate(tasks) if lo < psp <= lo + n), None)
        if task is not None and task != prev:
            if seq and causes is not None:
                causes.append(exc)
            seq.append(task)
            prev = task
    return seq


@contextmanager
def pc(f):
    with f.open("rb") as stream:
        sym = next(
            s
            for s in board.ELFFile(stream).get_section_by_name(".symtab").iter_symbols()
            if "machine6STACKS" in s.name
        )
    path = f.with_suffix(".jsonl")
    path.write_bytes(b"")
    with sp.Popen(
        [
            "node",
            "tools/n12/frames.mjs",
            f,
            str(sym["st_value"]),
            str(sym["st_size"]),
            path,
        ],
        stdout=sp.PIPE,
    ) as proc:
        try:
            with socket.create_connection(
                ("127.0.0.1", int(proc.stdout.readline())), timeout=20
            ) as sock:
                yield sock
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def run(arch, key, src, stats, threads, cycles=1, trace=True):
    d = P("target") / ("n12-" + arch + "-" + key)
    d.mkdir(parents=True, exist_ok=True)
    f = d / "monitor.elf"
    shutil.copyfile(src, f)
    probe = None
    if arch == "arm" and trace:
        meta = at.describe("rust", "monitor", d.name)
        probe = at.Trace(d, meta)
        probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.02
    log = []
    with board.device(d.name, f.stem, probe=probe) if arch == "arm" else pc(f) as s:
        s.settimeout(15)
        for tx, rx in history(levels * cycles, stats):
            if tx:
                s.sendall(bytes.fromhex(tx))
            data = board.receive(s, bytes.fromhex(rx))
            assert data.hex() == rx
            log.append([tx, data.hex()])
    assert sha(src) == sha(f)
    if probe:
        shutil.copyfile(probe.snapshot, f.with_suffix(".ram"))
    with f.open("rb") as stream:
        e = board.ELFFile(stream)
        sections = {s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2}
        symbols = {
            s.name: s["st_size"]
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_info"]["type"] == "STT_FUNC"
        }
    record = dict(
        sha=sha(f),
        history=log,
        sizes=measure(f, arch),
        sections=sections,
        symbols=symbols,
    )
    if probe:
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        seq = sequence(meta, raw)
        print(key, seq, flush=True)
        assert seq == [0] + ([1, 0] * (len(log) - 1) if threads else [])
        record.update(meta=meta, active=ar.replay(meta, raw), switches=seq)
        (out / (d.name + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    if arch == "ia32":
        record["ia32_frames"] = [
            json.loads(line)
            for line in f.with_suffix(".jsonl").read_text().splitlines()
        ]
    return record
