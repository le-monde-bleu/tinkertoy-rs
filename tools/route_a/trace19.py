"""Cortex-M3 QEMU exception paths and bounded recovery. No wall-clock model."""

import csv, gzip, itertools, json, shutil, struct, sys
from pathlib import Path
from stage import R19, R20, R21, OUT

ARCHIVE = R21 if OUT == R21 else R20 if OUT == R20 else R19
from verify16 import Replay
from board import device, receive, message
from measure import BASE, layout
from active_trace import Trace, build

ROOT = ARCHIVE / "exceptions"
CASES = list(
    itertools.product(
        ("Tagged", "OneShot", "Draining"), ("endpoint", "manual"), (0, 4, 16)
    )
)
IRQ = {11: "SVC", 15: "SysTick", 22: "UART1"}


def scenario(sock, p, delay):
    log = []

    def issue(op, n=0, value=0, code=5, serial=0, data=0):
        frame = struct.pack(
            "<BBBHBBB", 165, op, 0, n, value, op ^ (n & 255) ^ (n >> 8) ^ value, 90
        )
        sock.sendall(frame)
        rx = receive(sock, struct.pack("<BHB", code, serial, data))
        log.append([frame.hex(), rx.hex()])

    outcomes = []
    for i, why in [(1, "cancel"), (3, "timeout")]:
        issue(1, 65535 if i == 1 else 8, code=1, serial=i)
        if i == 1:
            issue(3, i)
        issue(5, value=0 if i == 1 else 16, code=18 if i == 1 else 20, serial=i)
        start = len(log)
        if p == "Tagged":
            issue(1, 65535, code=1, serial=i + 1)
            admitted = len(log)
            for _ in range(delay):
                issue(5, code=7)
            issue(2, i, 99, 6)
        else:
            for _ in range(delay + 1):
                issue(1, 65535, code=2)
            issue(2, 0, 99, 6)
            if p == "Draining":
                issue(1, 65535, code=2)
                issue(4, i + 1, code=6)
                issue(4, i)
            issue(1, 65535, code=1, serial=i + 1)
            admitted = len(log)
        issue(2, i + 1 if p == "Tagged" else 0, 42)
        issue(5, code=16, serial=i + 1, data=42)
        outcomes.append(
            [
                why,
                admitted - start,
                sum(bytes.fromhex(rx)[0] == 2 for tx, rx in log[start:]),
                len(log) - start,
            ]
        )
        issue(5, code=7)
        if p == "Draining":
            issue(4, i + 1)
    return log, outcomes


def segments(raw):
    # Callback fires before each instruction. The first callback of the next
    # mode is the exclusive end. A stopped in-progress final segment is censored.
    assert len(raw) % 32 == 8
    (total,) = struct.unpack_from("<Q", raw, len(raw) - 8)
    start = prev = 0
    active = 0
    samples = {k: [] for k in IRQ}
    for count, _, pc, sp, msp, psp, mode in struct.iter_unpack("<Q6I", raw[:-8]):
        assert prev < count <= total and (mode == 0 or mode in IRQ)
        prev = count
        if mode != active:
            if active:
                samples[active].append(count - start)
            start, active = count, mode
    assert all(samples.values())
    return total, active, samples


def capture(case, folder):
    p, v, d = case
    work = Path("target/trace19")
    work.mkdir(exist_ok=True)
    image = work / "monitor.elf"
    shutil.copyfile(ARCHIVE / "pairs18" / f"Shift-{p}-{v}" / image.name, image)
    tr = Trace(work, {"role": "monitor", "save": 0xFFFFFFFF})
    tr.icount = "shift=3,sleep=off"
    tr.startup_delay = 0.01
    with device(work.name, "monitor", probe=tr) as sock:
        header = receive(sock, message(0, BASE + layout(image)[3][0][0]))
        log, _ = scenario(sock, p, d)
    raw = tr.path.read_bytes()
    segments(raw)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "edges.gz").write_bytes(gzip.compress(raw, mtime=0))
    (folder / "frames.json").write_text(
        json.dumps(dict(header=header.hex(), frames=log)) + "\n"
    )
    shutil.copyfile(tr.snapshot, folder / "end.ram")


def summarize():
    irq = []
    recover = []
    for p, v, d in CASES:
        folder = ROOT / f"{p}-{v}-{d}"
        image = ARCHIVE / "pairs18" / f"Shift-{p}-{v}" / "monitor.elf"
        data = json.loads((folder / "frames.json").read_bytes())
        assert data["header"] == message(0, BASE + layout(image)[3][0][0]).hex()
        peer = Replay(data["frames"])
        log, outcomes = scenario(peer, p, d)
        assert not peer.items and log == data["frames"]
        assert len((folder / "end.ram").read_bytes()) == 8192
        for why, steps, busy, done in outcomes:
            assert steps == {"Tagged": 1, "OneShot": d + 3, "Draining": d + 6}[p]
            assert busy == {"Tagged": 0, "OneShot": d + 1, "Draining": d + 2}[p]
            recover.append([p, v, d, why, steps, busy, done])
        total, tail, samples = segments(
            gzip.decompress((folder / "edges.gz").read_bytes())
        )
        for k, x in samples.items():
            x.sort()
            irq.append(
                [
                    p,
                    v,
                    d,
                    IRQ[k],
                    len(x),
                    min(x),
                    x[(len(x) - 1) // 2],
                    x[(95 * len(x) - 1) // 100],
                    max(x),
                    sum(x),
                    total,
                    tail,
                ]
            )
    return {
        "irq.csv": (
            "protocol version delay exception calls min p50 p95 max instructions guest_total unfinished",
            irq,
        ),
        "recovery.csv": (
            "protocol version delay cause commands_to_admit busy commands_to_data",
            recover,
        ),
    }


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    build()
    for case in CASES:
        print(case, flush=True)
        capture(case, ROOT / "-".join(map(str, case)))
    for name, (fields, rows) in summarize().items():
        with (ROOT / name).open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([fields.split(), *rows])


if __name__ == "__main__":
    main()
