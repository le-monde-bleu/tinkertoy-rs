"""Additional device-level checks, kept separate from the measurement runs."""

from board import device, request, response, receive, message
from measure import layout
from pathlib import Path
import time, shutil, tempfile

# Separate copies prevent smoke checks from overwriting the recorded watermarks.
with tempfile.TemporaryDirectory(dir="target",prefix="check-") as tmp:
    out=Path(tmp)
    for image in Path("target/rust").glob("*.elf"):
        shutil.copyfile(image, out / image.name)
    with device(out.name, "gateway",rust_gateway=True) as s:
        s.sendall(bytes(32))
        for i in range(3):
            packet = request(i)
            for j in range(0, 32, 8):
                s.sendall(packet[j : j + 8])
                time.sleep(0.02)
            receive(s, response(i))
        s.sendall(b"".join(request(i) for i in range(3, 6)))
        receive(s, b"".join(response(i) for i in range(3, 6)))
        print("gateway malformed, fragmented, three-request burst PASS")
    with device(out.name, "monitor") as s:
        receive(s, message(0)[:4])
        receive(
            s, (0x20000000 + layout(out / "monitor.elf")[3][0][0]).to_bytes(4, "little")
        )
        receive(s, message(5))
        for level, expected in [(50, None), (51, 6), (30, None), (29, 5)]:
            s.sendall(message(3, level))
            if expected is not None:
                receive(s, message(expected))
            else:
                s.settimeout(0.35)
                try:
                    unexpected = s.recv(8)
                except TimeoutError:
                    pass
                else:
                    raise ValueError((level, unexpected))
                s.settimeout(14)
        print("monitor 50/51/30/29 PASS")
