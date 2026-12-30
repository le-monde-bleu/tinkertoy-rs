"""QEMU LM3S811EVB, UART1 via loopback. No network service is exposed externally."""

import socket, struct, subprocess, time, sys, statistics, json
from measure import layout, dump, connect_qmp, ELFFile
import re
from pathlib import Path
from contextlib import contextmanager
from time import perf_counter_ns


def message(kind, value=0):
    return struct.pack("<HHI", 0x4657, kind, value)


def request(value):
    return b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff" + struct.pack(
        "<I", value
    )


def response(value):
    return b"POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n" + struct.pack(
        "<I", value
    )


def receive(sock, expected):
    data = bytearray()
    while len(data) < len(expected):
        part = sock.recv(len(expected) - len(data))
        if not part:
            raise EOFError(data)
        data.extend(part)
    if data != expected:
        raise ValueError((data, expected))
    return data


@contextmanager
def pc_device(role):
    bridge = Path(__file__).resolve().parents[1] / "platforms/ia32/bridge.mjs"
    with subprocess.Popen(
        ["node", bridge, role, "0"], stdout=subprocess.PIPE, text=True
    ) as proc:
        try:
            port = int(proc.stdout.readline())
            with socket.create_connection(("127.0.0.1", port), timeout=15) as sock:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                yield sock
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=5)


def wait_gateway(proc, image):
    # UART1 carries no boot banner on this firmware. Host delay alone may
    # expire before PL011 initialization, particularly with tracing enabled.
    with image.open("rb") as file:
        table = ELFFile(file).get_section_by_name(".symtab")
        (idle,) = [
            sym
            for sym in table.iter_symbols()
            if ("5board4idle" in sym.name or sym.name == "_Z10idleThreadv")
            and sym["st_info"]["type"] == "STT_FUNC"
        ]
        lo = idle["st_value"] & ~1
        hi = lo + idle["st_size"]
    command = connect_qmp(proc)
    until = time.monotonic() + 5
    while time.monotonic() < until:
        regs = command("human-monitor-command", **{"command-line": "info registers"})
        match = re.search(r"R15=([0-9a-fA-F]+)", regs)
        if match and lo <= int(match[1], 16) < hi:
            return command
        time.sleep(0.01)
    raise TimeoutError("Gateway did not reach its idle loop")


@contextmanager
def device(version, role, console=None, probe=None):
    if version == "ia32":
        with pc_device(role) as sock:
            yield sock
        return
    qemu = next(
        Path("target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"), "qemu-system-arm"
    )
    image = Path("target") / version / (role + ".elf")
    if not image.is_file():
        raise FileNotFoundError(image)
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(8)
        port = server.getsockname()[1]
        args = [
            qemu,
            "-M",
            "lm3s6965evb" if version == "zephyr" else "lm3s811evb",
            "-cpu",
            "cortex-m3",
            "-display",
            "none",
            "-monitor",
            "none",
            "-serial",
            "null" if console is None else f"file:{console}",
            "-serial",
            f"tcp:127.0.0.1:{port}",
            "-kernel",
            image,
        ]
        args += ["-qmp", "stdio"]
        if probe is not None:
            args += probe.options()
        # Advance sleeping CPUs directly to the next tick. Keep the timed Gateway on wall time.
        if hasattr(probe, "icount"):
            args += ["-icount", probe.icount]
        elif (role == "monitor" and version not in ("eval", "stack-exp")) or (
            role == "actuator" and version in ("demo", "demo-uart")
        ):
            args += ["-icount", "shift=3,sleep=off"]
        if version in ("cpp", "cpp-fixed", "cpp-uart", "cpp-uart-idle", "demo", "demo-uart"):
            _, _, kernel, _ = layout(image)
            marker = image.with_suffix(".marker")
            marker.write_bytes(b"\xa5" * (8192 - kernel[0]))
            args += [
                "-device",
                f"loader,file={marker.as_posix()},addr={0x20000000+kernel[0]},force-raw=on",
            ]
        with subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            try:
                sock, _ = server.accept()
                with sock:
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    sock.settimeout(14)
                    if probe is not None:
                        probe.prepare()
                    time.sleep(getattr(probe, "startup_delay", 0.15))
                    if proc.poll() != None:
                        raise RuntimeError(proc.returncode)
                    command = (
                        wait_gateway(proc, image)
                        if role == "gateway" and version in ("rust", "cpp-uart", "fmt")
                        else None
                    )
                    try:
                        yield sock
                    finally:
                        time.sleep(0.05)
                        if proc.poll() is None:
                            target = image if probe is None else probe.snapshot
                            dump(
                                proc,
                                target,
                                65536 if version == "zephyr" else 8192,
                                command,
                            )
                            if hasattr(probe, "finish"):
                                probe.finish(proc)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)


def gateway(version, n):
    samples = []
    with device(version, "gateway") as sock:
        for i in range(n + 1):
            data = request(i)
            expect = response(i)
            start = perf_counter_ns()
            sock.sendall(data)
            receive(sock, expect)
            if i:
                samples.append((perf_counter_ns() - start) / 1e6)
    stats = [
        min(samples),
        max(samples),
        statistics.median(samples),
        statistics.mean(samples),
        statistics.pstdev(samples),
    ]
    print(version, "gateway", len(samples), "min/max/median/mean/sd", stats, flush=True)
    Path("target", version, "times.json").write_text(json.dumps(samples))


def event(sock, expected, strict=False):
    if strict:
        return receive(sock, expected)
    # A reference ISR may still be polling the RX register after consuming
    # a complete frame. A zero magic frame has no application semantics.
    # Record this intervention; never retry a partial reply or a timing trial.
    sock.settimeout(4)
    for attempt in range(4):
        try:
            first = sock.recv(1)
        except TimeoutError:
            if attempt == 3:
                raise
            print("event wait: sending invalid-magic padding", attempt + 1, flush=True)
            sock.sendall(bytes(8))
            continue
        if first != expected[:1]:
            raise ValueError((first, expected))
        return first + receive(sock, expected[1:])


def irrigation(version, *, route_test=False, strict=False):
    strict = strict or route_test or version in ("cpp-uart-idle", "demo-uart")
    with device(version, "actuator") as a, device(version, "monitor") as m:
        for kind, sock in enumerate([m, a]):
            sock.settimeout(35)
            receive(sock, message(kind)[:4])
            address = b""
            while len(address) < 4:
                chunk = sock.recv(4 - len(address))
                if not chunk:
                    raise EOFError()
                address += chunk
            base = int.from_bytes(address, "little")
            image = Path("target", version, ("monitor", "actuator")[kind] + ".elf")
            if base != 0x20000000 + layout(image)[3][0][0]:
                raise ValueError(hex(base))
            if route_test:
                receive(sock, b"R11+")
        m.sendall(message(3, 25))
        a.sendall(event(m, message(5), strict))
        print(version, "dry", flush=True)
        time.sleep(0.25)
        m.sendall(message(3, 65))
        a.sendall(event(m, message(6), strict))
        event(a, message(7), strict)
        print(version, "wet ack", flush=True)
        if route_test:
            m.sendall(message(3, 25))
            a.sendall(receive(m, message(5)))
            time.sleep(0.25)
            m.sendall(message(3, 65))
            a.sendall(receive(m, message(6)))
            receive(a, message(7))
        a.sendall(message(4, 0))
        time.sleep(0.05)
        a.sendall(message(5))
        event(a, message(8), strict)
        print(version, "empty", flush=True)


if __name__ == "__main__":
    version = sys.argv[1]
    if "water" not in sys.argv:
        gateway(version, int(sys.argv[2]) if len(sys.argv) > 2 else 1000)
    if "gateway" not in sys.argv:
        irrigation(version)
