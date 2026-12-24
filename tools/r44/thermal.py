"""Repeat the exact five ARM exchanges on fresh QEMU invocations without retries."""

import sys, json, time
from pathlib import Path

sys.path.insert(0, "tools/paper")
from downstream23 import device, receive, message, stack

folder = Path("target/thermal44-arm")
expected = json.loads(
    Path("results/paper/r23/downstream/arm/thermal/frames.json").read_bytes()
)[1:]
rows = []
for i in range(20):
    with device(folder.name, "monitor") as sock:
        sock.settimeout(4)
        receive(sock, message(15, stack(folder / "monitor.elf", "arm")))
        current = []
        for tx, rx in expected:
            sock.sendall(bytes.fromhex(tx))
            current.append([tx, receive(sock, bytes.fromhex(rx)).hex()])
        assert current == expected
        rows.append(len(current))
        print(i, len(current), flush=True)
Path("../../results/foundation/r44/thermal-repeat.json").write_text(
    json.dumps(rows) + "\n", newline="\n"
)
