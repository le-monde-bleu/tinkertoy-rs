"""R24 EdgeControl independent UART driver and evidence replay. Run at repo root."""

import csv, io, json, math, shutil, struct, subprocess as sp, sys, tempfile, time
from pathlib import Path
from downstream23 import stack, device, pc, receive, message
from compare23 import measure, sha, read

ROOT = Path("results/paper/r24")
OUT = ROOT / "edge"
CHECK = "--check" in sys.argv
ARCHES = ("arm", "ia32")


def word(op, id, value=0):
    return struct.pack("<BHB", op, id, value)


def drive(sock, base, size, dual, preempt, history):
    # Test oracle does not call target code. Every event must have exactly
    # its expected reply before the peer sends the next command.
    index = 0
    ring = [0] * 4
    enabled = False
    latencies = []
    path = "periodic"

    def exchange(tx, n=4):
        nonlocal index
        if sock is None:
            record = history[index]
            assert record["path"] == path and record["tx"] == tx.hex()
            rx = bytes.fromhex(record["rx"])
            assert len(rx) == n
        else:
            t = time.perf_counter_ns()
            sock.sendall(tx)
            rx = b""
            while len(rx) < n:
                part = sock.recv(n - len(rx))
                if not part:
                    raise EOFError(rx)
                rx += part
            record = dict(
                path=path,
                tx=tx.hex(),
                rx=rx.hex(),
                us=(time.perf_counter_ns() - t) // 1000,
            )
            history.append(record)
        index += 1
        assert record["us"] >= 0
        if tx[0] == 9 and n > 4:
            latencies.append(record["us"])
        return rx

    def event(op, id, v=0, ok=True):
        rx = exchange(word(op, id, v))
        assert rx == word(128 | op if ok else 255, id, op), (index, op, id, rx)

    def sample(id, v, client=0):
        event(1, id, client)
        if v == 125:
            event(2, id, 126, False)
        event(2, id, v)
        event(3, id)
        if id % 2:
            event(5, id)
            event(7, id, ok=False)
            event(4, id)
        else:
            event(4, id)
            event(7, id, ok=False)
            event(5, id)

    def consume(id, v):
        nonlocal enabled
        ring.pop(0)
        ring.append(v)
        hot = int(v >= 80)
        rx = exchange(word(7, id), 8)
        assert rx[:4] == word(41, id, v)
        if hot:
            origin = int.from_bytes(rx[4:], "little")
            assert base < origin < base + size
            event(8, id, 1, False)
            rx = exchange(word(9, id), 32)
            fields = [rx[i : i + 4] for i in range(0, 32, 4)]
            mean = word(44, id, sum(ring) // 4)
            assert fields.pop(-1 if preempt else 0) == mean
            cmd, parent, inner, end, resume, restored, after = fields
            assert (cmd, end, resume) == (word(42, id, 1), word(43, id), word(45, id))
            assert parent == restored
            p, q, r = [int.from_bytes(x, "little") for x in (parent, inner, after)]
            assert base <= q < p < base + size and p == r
            assert p % 4 == q % 4 == r % 4 == 0
            event(9, id, ok=False)
        else:
            assert rx[4:] == word(42, id)
        event(8, id, 1 - hot, False)
        confirmed = exchange(word(8, id, hot))
        assert confirmed == word(46, id, hot + 2 * (hot != enabled))
        enabled = hot
        event(8, id, hot, False)
        event(7, id, ok=False)

    event(1, 0, ok=False)
    event(1, 2, ok=False)
    for id, v in enumerate([0, 79, 80, 125], 1):
        sample(id, v)
        consume(id, v)
    path = "burst"
    event(1, 5)
    event(1, 6, 0, False)
    if dual:
        event(1, 6, 1)
        event(2, 5, 79)
        event(2, 6, 125)
        event(5, 6)
        event(3, 5)
        event(3, 6)
        event(4, 6)
        event(4, 5)
        event(5, 5)
        event(1, 7, 0, False)
        consume(6, 125)
        consume(5, 79)
    else:
        event(2, 5, 79)
        event(3, 5)
        event(5, 5)
        event(4, 5)
        event(1, 6, 1, False)
        consume(5, 79)
        sample(6, 125)
        consume(6, 125)
    path = "late"
    event(1, 7)
    event(6, 7)
    event(1, 8, 0, False)
    event(2, 7, 125)
    event(5, 7)
    event(7, 7, ok=False)
    event(3, 7)
    event(1, 8, 0, False)
    event(4, 7)
    event(7, 7, ok=False)
    event(9, 7, ok=False)
    path = "recovery"
    sample(8, 80)
    event(5, 7, ok=False)
    event(6, 7, ok=False)
    consume(8, 80)
    sample(9, 30)
    consume(9, 30)
    assert not enabled
    assert len(history) == index
    return latencies


def capture(fw, app, folder, arch, dual, preempt):
    work = Path("target/edge24-test")
    image = work / "monitor.elf"
    sp.run(
        [
            sys.executable,
            fw / "sdk/compose.py",
            "build",
            app,
            "--platform",
            arch,
            "-o",
            image,
        ],
        check=True,
    )
    folder.mkdir(parents=True, exist_ok=True)
    base = stack(image, arch)
    history = []
    with device(work.name, "monitor") if arch == "arm" else pc("edge", image) as sock:
        sock.settimeout(12)
        receive(sock, message(0, base))
        drive(sock, base, 1024 if arch == "arm" else 4096, dual, preempt, history)
    for f in [image, app / "system.toml"] + (
        [image.with_suffix(".ram")] if arch == "arm" else []
    ):
        shutil.copyfile(f, folder / f.name)
    (folder / "uart.json").write_text(
        json.dumps(history, indent=2) + "\n", newline="\n"
    )


def main():
    assert __debug__
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(
        "arch clients scheduler exchanges file_B static_or_loaded_B msp task alarms min_us median_us max_us sha256".split()
    )
    with tempfile.TemporaryDirectory(dir="target") as root:
        base = Path(root).resolve()
        fw = base / "framework"
        app = base / "edge-client"
        if not CHECK:
            for d in ("src", "platforms", "sdk", "components/control", "apps/edge"):
                shutil.copytree(
                    d, fw / d, ignore=shutil.ignore_patterns("target", "__pycache__")
                )
            for f in ("board.ld", "Cargo.toml", "Cargo.lock"):
                shutil.copyfile(f, fw / f)
            sp.run(
                [sys.executable, fw / "sdk/compose.py", "new", "edge", app], check=True
            )
            shutil.rmtree(fw / "apps")
            deps = json.loads(
                sp.check_output(
                    ["cargo", "metadata", "--offline", "--format-version", "1"], cwd=app
                )
            )
            assert sorted(p["name"] for p in deps["packages"]) == [
                "edge-client",
                "tt-interfaces",
            ]
            for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
                sp.run(
                    ["cargo", "build", "--locked", "--offline", "--target", target],
                    cwd=app,
                    check=True,
                )
        for clients in [1, 2]:
            for scheduler in ["cooperative", "preempt"]:
                spec = (
                    Path("apps/edge/system.toml")
                    .read_text()
                    .replace("preempt", scheduler)
                    .replace("clients = 2", f"clients = {clients}")
                )
                for arch in ARCHES:
                    folder = OUT / arch / f"{clients}-{scheduler}"
                    image = folder / "monitor.elf"
                    if not CHECK and not (
                        "--resume" in sys.argv and (folder / "uart.json").exists()
                    ):
                        (app / "system.toml").write_text(spec)
                        capture(
                            fw, app, folder, arch, clients == 2, scheduler == "preempt"
                        )
                    assert (folder / "system.toml").read_text() == spec
                    history = json.loads((folder / "uart.json").read_bytes())
                    times = sorted(
                        drive(
                            None,
                            stack(image, arch),
                            1024 if arch == "arm" else 4096,
                            clients == 2,
                            scheduler == "preempt",
                            history,
                        )
                    )
                    writer.writerow(
                        [
                            arch,
                            clients,
                            scheduler,
                            len(history),
                            *measure(image, arch),
                            len(times),
                            times[0],
                            (times[1] + times[2]) / 2,
                            times[-1],
                            sha(image),
                        ]
                    )
                    print("PASS", folder, len(history), flush=True)
    if not CHECK:
        (OUT / "matrix.csv").write_text(table.getvalue(), newline="\n")
    assert (OUT / "matrix.csv").read_text() == table.getvalue()


if __name__ == "__main__":
    main()
