"""Round 8: UART1 trace, with no invalid frames or retries."""

import argparse, hashlib, json, re, time, zipfile
from pathlib import Path

OUT = Path("results/2026-12-18-uart")
EVENTS = (
    "pl011_fifo_rx_put",
    "pl011_read_fifo",
    "pl011_irq_state",
    "pl011_write",
    "nvic_set_pending",
    "nvic_acknowledge_irq",
    "nvic_complete_irq",
)
CASES = {
    "immediate": ("actuator", 8),
    "split": ("actuator", 3),
    "soil": ("monitor", 3),
    "burst": ("gateway", 3),
    "water": ("actuator", 3),
}
VERSIONS = ("cpp", "cpp-uart", "rust-before", "rust")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def live(versions=("cpp-uart","rust"), *, include_gateway=True):
    """Without plugins or icount override. No padding, no retries."""
    from board import device, gateway, message, receive
    from measure import layout

    out = {}

    for v in versions:
        out[v] = {}
        if include_gateway:
            gateway(v, 1000)
            out[v]["gateway"]=1000
        for role in ["monitor", "actuator"]:
            version = "cpp-uart-idle" if role == "actuator" and v == "cpp-uart" else v
            image = Path("target", version, role + ".elf")
            with device(version, role) as sock:
                sock.settimeout(12)
                receive(
                    sock,
                    message(
                        int(role == "actuator"), 0x20000000 + layout(image)[3][0][0]
                    ),
                )
                if role == "monitor":
                    receive(sock, message(5))
                    for level, event in [(65, 6), (25, 5), (65, 6)]:
                        for byte in message(3, level):
                            sock.sendall(bytes([byte]))
                            time.sleep(0.005)
                        receive(sock, message(event))
                    out[v][role] = 3
                else:
                    for i in range(32):
                        for k in (5, 6):
                            b = message(k)
                            cut = i % 7 + 1
                            sock.sendall(b[:cut])
                            time.sleep(0.01)
                            sock.sendall(b[cut:])
                            time.sleep(0.025)
                        receive(sock, message(7))
                    out[v]["actuator"] = {
                        "cycles": 32,
                        "variant": version,
                        "sha256": sha(image.read_bytes()),
                    }
                print(version, role, "pass", flush=True)

    return out


def one(root, v, case, index):
    from active_trace import Trace, describe
    from board import device, message, request, response

    class TraceUART(Trace):
        startup_delay = 0 if case == "immediate" else 0.15

        def options(self):
            events = root / "events"
            events.write_text("\n".join(EVENTS) + "\n")
            return super().options() + [
                "-trace",
                f"events={events.as_posix()},file={(root/'uart.log').as_posix()}",
            ]

    role = CASES[case][0]
    root.mkdir(parents=True, exist_ok=False)
    m = describe(v.split("-")[0], role, v)
    probe = TraceUART(root, m)
    actions = []
    m.update(
        version=v,
        case=case,
        index=index,
        actions=actions,
        timeout=False,
        delay=probe.startup_delay,
    )
    with device(v, role, probe=probe) as sock:
        sock.settimeout(5 if role == "monitor" else 1.2)
        start = time.monotonic_ns()

        def record(direction, b):
            actions.append([direction, (time.monotonic_ns() - start) // 1000, b.hex()])

        def send(b):
            sock.sendall(b)
            record("tx", b)

        def expect(b):
            data = b""
            while len(data) < len(b):
                try:
                    part = sock.recv(len(b) - len(data))
                except TimeoutError:
                    record("partial", data)
                    m["timeout"] = b.hex()
                    raise
                if not part:
                    raise EOFError(data)
                data += part
            record("rx", data)
            if data != b:
                raise ValueError((data, b))

        def split(b):
            send(b[:3])
            time.sleep(0.04)
            send(b[3:])

        try:
            if role == "gateway":
                for i in range(3):
                    split(request(i))
                    expect(response(i))
                send(b"".join(request(i) for i in range(3, 6)))
                for i in range(3, 6):
                    expect(response(i))
            else:
                expect(message(int(role == "actuator"), m["stacks"]["shared"][0]))
                if case == "soil":
                    expect(message(5))
                    for level, k in [(65, 6), (25, 5), (65, 6)]:
                        split(message(3, level))
                        expect(message(k))
                elif case == "water":
                    for kind, value, k in [
                        (5, 0, 0),
                        (6, 0, 7),
                        (4, 0, 0),
                        (5, 0, 8),
                        (4, 1, 0),
                        (5, 0, 0),
                        (6, 0, 7),
                    ]:
                        send(message(kind, value))
                        if k:
                            expect(message(k))
                        time.sleep(0.05)
                else:
                    (split if case == "split" else send)(message(5))
                    time.sleep(0.05)
                    send(message(6))
                    expect(message(7))
        except TimeoutError:
            if not m["timeout"]:
                raise
    (root / "meta.json").write_text(json.dumps(m, indent=2))
    print(v, case, index, "timeout" if m["timeout"] else "PASS", flush=True)


def collect(work):
    from active_trace import build

    build()
    # Recover the frozen pre-fix binaries from round 7.
    prev = Path("results/2026-12-18-stack")
    with zipfile.ZipFile(prev / "traces.zip") as z:
        for role in ("monitor", "actuator", "gateway"):
            dest = Path("target/rust-before", role + ".elf")
            dest.parent.mkdir(exist_ok=True)
            if not dest.exists():
                dest.write_bytes(z.read("rust-" + role + ".elf"))
            if (
                sha(dest.read_bytes())
                != json.loads((prev / "summary.json").read_text())[f"rust-{role}-0"][0][
                    "sha256"
                ]
            ):
                raise ValueError(dest)
    for case, (_, n) in CASES.items():
        for v in VERSIONS:
            for i in range(n):
                one(work / f"{v}-{case}-{i}", v, case, i)


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def pack(work, out):
    out.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(out / "uart.zip", "x", zipfile.ZIP_DEFLATED) as z:
        for v in VERSIONS:
            for role in ("monitor", "actuator", "gateway"):
                z.write(Path("target", v, role + ".elf"), v + "-" + role + ".elf")
            for case, (_, n) in CASES.items():
                for i in range(n):
                    name = f"{v}-{case}-{i}"
                    for f in ("meta.json", "uart.log", "end.regs", "end.ram"):
                        z.write(work / name / f, name + "/" + f)
    (out / "sha256.txt").write_text(sha((out / "uart.zip").read_bytes()) + "\n")


def analyze(z, v, case, i):
    name = f"{v}-{case}-{i}"

    def read(f):
        return z.read(name + "/" + f)

    meta = json.loads(read("meta.json"))
    role = CASES[case][0]
    check(
        (meta["version"], meta["case"], meta["index"], meta["role"])
        == (v, case, i, role),
        name,
    )
    check(sha(z.read(v + "-" + role + ".elf")) == meta["sha256"], name)
    regs = read("end.regs").decode()
    pc = int(regs.split("R15=")[1][:8], 16)
    ipsr = int(regs.split("XPSR=")[1][:8], 16) & 511
    tx = b"".join(bytes.fromhex(b) for a, _, b in meta["actions"] if a == "tx")
    rx = b"".join(bytes.fromhex(b) for a, _, b in meta["actions"] if a != "tx")
    log = read("uart.log").decode()
    fifo = bytes.fromhex("".join(re.findall(r"new char 0x([0-9a-fA-F]{2})", log)))
    writes = bytes(
        int(x, 16) & 255 for x in re.findall(r"value 0x([0-9a-fA-F]+) reg DR", log)
    )
    check(
        tx.startswith(fifo) and rx == writes,
        (name, len(tx), len(fifo), len(rx), len(writes)),
    )
    reads = log.count("pl011_read_fifo")
    entries = log.count("acknowledge IRQ: 22 ")
    exits = log.count("complete IRQ 22 ")
    pending = False
    active = False
    depth = 0
    fifo_enabled = False
    reset = 0
    cleared = 0
    for line in log.splitlines():
        if "read_count now" in line:
            depth = int(line.split()[-1])
        if "reg LCRH" in line:
            enabled = bool(int(line.split("value ")[1].split()[0], 16) & 16)
            if enabled != fifo_enabled:
                reset += depth
                depth = 0
            fifo_enabled = enabled
        if "reg ICR" in line:
            cleared = depth
        if "acknowledge IRQ: 22 " in line:
            active = True
        if "complete IRQ 22 " in line:
            active = False
        if "pending irq 22 " in line and active:
            pending = True
    check(len(fifo) == reads + reset + depth, (name, reads, reset, depth))
    if v in ("rust", "cpp-uart") and role != "gateway":
        check(0 < log.index("reg LCRH") < log.index("reg DR"), name)
    if v == "cpp":
        check(meta["original"], name)
    if not meta["timeout"]:
        check(
            len(tx)
            == reads
            == dict(immediate=16, split=16, soil=24, burst=192, water=56)[case]
            and len(rx)
            == dict(immediate=16, split=16, soil=40, burst=324, water=32)[case],
            name,
        )
        result = "pass"
    elif reset and reads + reset == len(tx) and ipsr == 0:
        result = "boot-flush"
    elif ipsr == 22 and pending and entries > exits and reads == len(tx) and not depth:
        result = "empty-reentry"
    elif cleared and depth and ipsr == 0:
        result = "fifo-stranded"
    else:
        result = "other-timeout"
    return dict(
        name=name,
        result=result,
        pc=hex(pc),
        ipsr=ipsr,
        tx=len(tx),
        rx=len(rx),
        enqueued=len(fifo),
        reads=reads,
        reset=reset,
        final_depth=depth,
        depth_at_last_icr=cleared,
        entries=entries,
        exits=exits,
        repend=pending,
    )


def report(out):
    path = out / "uart.zip"
    check(
        sha(path.read_bytes()) == (out / "sha256.txt").read_text().strip(),
        "archive digest",
    )
    rows = []
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, "CRC")
        for v in VERSIONS:
            for case, (_, n) in CASES.items():
                batch = [analyze(z, v, case, i) for i in range(n)]
                print(v, case, [r["result"] for r in batch])
                rows.extend(batch)
    extra = out / "gateway-check.zip"
    if extra.exists():
        with zipfile.ZipFile(extra) as z:
            check(z.testzip() is None, "gateway CRC")
            for i in range(3):
                check(analyze(z, "cpp-uart", "burst", i)["result"] == "pass", i)
        print("Gateway follow-up: 3/3")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        type=Path,
        help="run supplemental tests without plugins and write JSON",
    )
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--pack", type=Path, help="pack an existing run directory")
    parser.add_argument(
        "--collect", type=Path, help="collect in a new work directory and pack"
    )
    args = parser.parse_args()
    if args.live:
        if args.live.exists():
            raise FileExistsError(args.live)
        args.live.write_text(json.dumps(live(), indent=2) + "\n")
        raise SystemExit
    if args.collect or args.pack:
        if args.out.exists():
            raise FileExistsError(args.out)
        if args.collect:
            collect(args.collect)
        pack(args.collect or args.pack, args.out)
    rows = report(args.out)
    summary = args.out / "summary.json"
    if args.collect or args.pack:
        summary.write_text(json.dumps(rows, indent=2) + "\n")
    check(rows == json.loads(summary.read_text()), "summary mismatch")
    check(
        all(
            r["result"] == "pass"
            for r in rows
            if r["name"].startswith("cpp-uart-")
            or (
                r["name"].startswith("rust-")
                and not r["name"].startswith("rust-before-")
            )
        ),
        "fixed firmware regression",
    )
