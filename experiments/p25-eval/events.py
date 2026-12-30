"""UART-bounded event paths. Preserve the closed-loop board's monitor clock."""

from pathlib import Path as P
import sys, subprocess as sp, statistics as st
from collections import defaultdict

assert __debug__
w = P(sys.argv[1]).resolve()
ns = {"__name__": "paired_events"}
src = P("experiments/compare/loop.py").read_text()
assert src.count("sp.Popen(args,") == 1
exec(
    src.replace(
        "sp.Popen(args,", """sp.Popen(args+["-plugin","./events.dll"],cwd=w,"""
    ),
    ns,
)
r = ns["r"]
tx, rx = ns["message"], ns["receive"]
source = P("experiments/phase1/uart.rs").resolve()
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--crate-type",
        "cdylib",
        "-Cpanic=abort",
        "-O",
        source,
        "-o",
        w / "events.dll",
    ],
    check=True,
)


def trial(role, label, index):
    image = ns["image"](label, role)
    mon = role == "monitor"
    with ns["board"](image, role) as s:
        rx(s, tx(0 if mon else 1)[:4])
        raw = b""
        while len(raw) < 4:
            b = s.recv(4 - len(raw))
            if not b:
                raise EOFError()
            raw += b
        assert 0x20000000 <= int.from_bytes(raw, "little") < 0x20010000
        if mon:
            rx(s, tx(5))
        else:
            s.sendall(tx(4, 0))
        for j in range(22):
            s.sendall(tx(3, 25 if j % 2 else 65) if mon else tx(5))
            rx(s, tx((5 if j % 2 else 6) if mon else 8))
    log = [list(map(int, x.split())) for x in (w / "io.txt").read_text().splitlines()]
    assert [b for a, b in log] == [1] * 8 + [int(mon)] * 8 + ([0] * 8 + [1] * 8) * 22
    raw = [[log[i + j][0] for j in (0, 7, 8, 15)] for i in range(16, len(log), 16)]
    print(
        role, label, index, st.median(d - a + 1 for a, b, c, d in raw[2:]), flush=True
    )
    return dict(role=role, system=label, index=index, sha256=r.sha(image), raw=raw)


systems = ["cpp", "rust", "freertos", "zephyr"]
for role in sys.argv[2:] or ["monitor", "actuator"]:
    blocks = [
        trial(role, label, i) for i in range(4) for label in systems[i:] + systems[:i]
    ]
    r.write(
        w / "out" / ("events-" + role + ".json"),
        dict(source=r.sha(source), qemu=r.sha(ns["qemu"]), warm=2, blocks=blocks),
    )
