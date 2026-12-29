"""Uninstrumented loopback and separate MMIO-bounded instruction runs."""

import socket, time, statistics as st
from run import P, sha, sys, sp, read, write, deps, here, env

sys.path[:0] = ["tools", str(deps.parent / ".emu")]
from board import receive, request, response
from measure import connect_qmp


def stats(x):
    return dict(
        n=len(x),
        minimum=min(x),
        median=st.median(x),
        mean=st.mean(x),
        sd=st.stdev(x),
        p95=sorted(x)[int(0.95 * len(x)) - 1],
        maximum=max(x),
    )


w = P(sys.argv[1]).resolve()
out = w / "out"
qemu = next(deps.glob("xpack-qemu-*/bin/qemu-system-arm.exe"))
assert (
    sha(qemu)
    == read(w / "experiments/p1/baseline.json")["n30"]["historical_tools"][
        "target/xpack-qemu-arm-9.2.4-1/bin/qemu-system-arm.exe"
    ]
)
images = dict(
    cpp=w / "results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf",
    rust=w / "target/thumbv7m-none-eabi/release/gateway",
)
if sys.argv[2:3] == ["--pair"]:
    images = dict(before=P(sys.argv[3]).resolve(), after=images["rust"])
    if sha(images["before"]) == sha(images["after"]):
        raise ValueError("identical comparison binaries")
    del sys.argv[2:4]
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--crate-type",
        "cdylib",
        "-Cpanic=abort",
        "-O",
        here / "uart.rs",
        "-o",
        w / "uart.dll",
    ],
    check=True,
)
warm = 10


def trial(kind, label, block, n):
    instrument = kind == "guest"
    log = w / "io.txt"
    if instrument and log.exists():
        log.unlink()
    ns = []
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(10)
        args = [
            qemu,
            "-M",
            "lm3s811evb",
            "-cpu",
            "cortex-m3",
            "-display",
            "none",
            "-monitor",
            "none",
            "-serial",
            "null",
            "-serial",
            f"tcp:127.0.0.1:{server.getsockname()[1]},nodelay=on",
            "-kernel",
            images[label],
            "-qmp",
            "stdio",
        ]
        if instrument:
            args += ["-plugin", "./uart.dll"]
        with sp.Popen(args, cwd=w, stdin=sp.PIPE, stdout=sp.PIPE, env=env) as proc:
            try:
                with server.accept()[0] as sock:
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    sock.settimeout(5)
                    connect_qmp(proc)
                    time.sleep(0.4)
                    for j in range(-warm, n):
                        i = block * n + j if j >= 0 else 10000 + j
                        tx, rx = request(i), response(i)
                        assert len(tx) == 32 and len(rx) == 54
                        start = time.perf_counter_ns()
                        sock.sendall(tx)
                        receive(sock, rx)
                        elapsed = time.perf_counter_ns() - start
                        if j >= 0:
                            ns.append(elapsed)
                    proc.stdin.write(b'{"execute":"quit"}\n')
                    proc.stdin.flush()
                    assert proc.wait(timeout=8) == 0
            finally:
                if proc.poll() is None:
                    proc.kill()
    if not instrument:
        return ns
    pairs = [list(map(int, l.split())) for l in log.read_text().splitlines()]
    assert len(pairs) == (n + warm) * 86, len(pairs)
    assert [k for i, k in pairs] == ([0] * 32 + [1] * 54) * (n + warm)
    return [
        [pairs[j][0], pairs[j + 31][0], pairs[j + 32][0], pairs[j + 85][0]]
        for j in range(86 * warm, len(pairs), 86)
    ]


for kind in sys.argv[2:] or ["guest", "rtt"]:
    assert kind in ("guest", "rtt")
    result = dict(
        elf={k: sha(p) for k, p in images.items()}, qemu=sha(qemu), warm=warm, blocks=[]
    )
    if kind == "guest":
        result.update(plugin=sha(w / "uart.dll"), source=sha(here / "uart.rs"))
    for block in range(10):
        for label in list(images)[::1 if block % 2 == 0 else -1]:
            x = trial(kind, label, block, 100)
            result["blocks"].append(dict(system=label, index=block, raw=x))
            print(kind, block, label, flush=True)
    for label in images:
        x = [
            v for row in result["blocks"] if row["system"] == label for v in row["raw"]
        ]
        assert len(x) == 1000
        result[label] = (
            dict(
                first_to_last=stats([d - a + 1 for a, b, c, d in x]),
                last_to_last=stats([d - b + 1 for a, b, c, d in x]),
                receive=stats([b - a + 1 for a, b, c, d in x]),
                translate=stats([c - b for a, b, c, d in x]),
                send=stats([d - c for a, b, c, d in x]),
            )
            if kind == "guest"
            else stats([n / 1e6 for n in x])
        )
        print(label, result[label])
    write(out / (kind + ".json"), result)
