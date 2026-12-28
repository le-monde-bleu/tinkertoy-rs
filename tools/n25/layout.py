"""Report target layouts from a diagnostic image, never the measured binary."""

import sys, json, gzip
from pathlib import Path as P

assert __debug__ and sys.argv[1] in ("arm", "ia32")
a = sys.argv[1]
sys.path.insert(0, "tools/n10")
import external as ext
from boot import board, sha

work = P("target") / ("blind25-" + a)
p = work / "source/examples/n15/pipeline"
f = p / "system.rs"
saved = f.read_bytes()
assert saved == P("examples/n15/pipeline/system.rs").read_bytes()
body = b"""
        use core::mem::size_of;
        use tinkertoy_rs::{request::{Shift,Ring},modules::Job};
        write(&[size_of::<fifo::Circular<Job,2>>() as u8,
            size_of::<Shift<Job>>() as u8, size_of::<Ring<()>>() as u8]);
"""
old = b"write(&[jobs::pipeline()]);"
assert saved.count(old) == 1
try:
    f.write_bytes(saved.replace(old, body))
    target = ext.targets[a]
    cache = (work / "cache").resolve()
    ext.cargo(
        p.resolve(),
        "build",
        "--release",
        "--frozen",
        "--target",
        target,
        extra={"CARGO_TARGET_DIR": str(cache)},
    )
    image = work / "monitor.elf"
    image.write_bytes((cache / target / "release/node").read_bytes())
    with (
        board.device(work.name, "monitor")
        if a == "arm"
        else board.pc("pipeline", image)
    ) as sock:
        sock.settimeout(30)
        if a == "arm":
            board.receive(sock, board.message(0, board.stack(image, a)))
        data = b""
        while len(data) < 3:
            packet = sock.recv(3 - len(data))
            assert packet
            data += packet
    report = dict(sha=sha(image), circular=data[0], shift=data[1], ring=data[2])
    print(a, report)
    out = P("results/open-assembly/n25") / ("layout-" + a)
    out.with_suffix(".json").write_text(
        json.dumps(report, indent=2) + "\n", newline="\n"
    )
    out.with_suffix(".elf.gz").write_bytes(gzip.compress(image.read_bytes(), mtime=0))
finally:
    f.write_bytes(saved)
