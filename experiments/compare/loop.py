"""Three simultaneously live boards. Host bridges EMPTY to a CoAP POST."""

import sys, socket, time, subprocess as sp
from contextlib import contextmanager, ExitStack
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

sys.path[:0] = ["experiments/tools", str(r.deps.parent / ".emu")]
from board import message, request, response, receive
from measure import connect_qmp

w = P(sys.argv[1])
qemu = next(r.deps.glob("xpack-qemu-*/bin/qemu-system-arm.exe"))
roles = ["monitor", "actuator", "gateway"]


def image(system, role):
    if system == "word":
        return w / "word.elf" if role == "gateway" else image("rust", role)
    if system == "rust":
        return w / "target/thumbv7m-none-eabi/release" / role
    if system == "cpp":
        return (
            w
            / "results/2026-12-18-acceptance/accept-apps"
            / ("cpp-uart-" + ("idle-" if role == "actuator" else "") + role + ".elf")
        )
    return w / "target" / system / (role + ".elf")


@contextmanager
def board(p, role):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        s.settimeout(12)
        args = [
            qemu,
            "-M",
            "lm3s6965evb",
            "-display",
            "none",
            "-monitor",
            "none",
            "-serial",
            "null",
            "-serial",
            f"tcp:127.0.0.1:{s.getsockname()[1]},nodelay=on",
            "-kernel",
            p,
            "-qmp",
            "stdio",
        ]
        if role == "monitor":
            args.extend(["-icount", "shift=8,sleep=off"])
        with sp.Popen(args, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
            try:
                with s.accept()[0] as sock:
                    sock.settimeout(20)
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    connect_qmp(proc)
                    yield sock
                    proc.stdin.write(b'{"execute":"quit"}\n')
                    proc.stdin.flush()
                    assert proc.wait(timeout=8) == 0
            finally:
                if proc.poll() is None:
                    proc.kill()


def run(system):
    log = []
    paths = {k: image(system, k) for k in roles}
    with ExitStack() as stack:
        m, a, g = [stack.enter_context(board(paths[k], k)) for k in roles]

        def send(s, data):
            s.sendall(data)
            log.append(["to", roles[[m, a, g].index(s)], data.hex()])

        def get(s, data):
            b = receive(s, data)
            log.append(["from", roles[[m, a, g].index(s)], b.hex()])
            return b

        for s, id in [(m, 0), (a, 1)]:
            get(s, message(id)[:4])
            addr = s.makefile("rb", buffering=0)
            with addr:
                raw = b""
                while len(raw) < 4:
                    part = addr.read(4 - len(raw))
                    if not part:
                        raise EOFError()
                    raw += part
            assert 0x20000000 <= int.from_bytes(raw, "little") < 0x20010000
            log[-1][-1] += raw.hex()
        time.sleep(0.4)

        def forward(value):
            if value is not None:
                send(m, message(3, value))
            send(a, get(m, message(6 if value == 65 else 5)))
            time.sleep(0.05)

        forward(None)
        forward(65)
        get(a, message(7))
        for cycle in range(3):
            send(a, message(4, 0))
            forward(25)
            alert = get(a, message(8))
            value = int.from_bytes(alert[2:4], "little") + 256 * cycle
            send(g, request(value))
            get(g, response(value))
            send(a, message(4, 1))
            forward(65)
            forward(25)
            forward(65)
            get(a, message(7))
    r.write(
        w / "out" / ("loop-" + system + ".json"),
        dict(qemu=r.sha(qemu), elf={k: r.sha(p) for k, p in paths.items()}, events=log),
    )
    print(system, len(log), flush=True)


if __name__ == "__main__":
    for system in sys.argv[2:] or ["cpp", "rust", "freertos", "zephyr"]:
        run(system)
