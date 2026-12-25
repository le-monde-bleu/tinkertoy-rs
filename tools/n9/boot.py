"""Independent UART reader for the four external N9 images."""

from pathlib import Path as P
import sys, hashlib, json, shutil, os

assert __debug__
sys.path[:0] = [
    "tools",
    "tools/route_a",
    "tools/paper",
    "sdk",
    os.getenv("N9_EMU", "../tinkertoy-rs-native/.emu"),
]
import platform20 as board
from compare23 import measure

d = P("results/open-assembly/n9")
d.mkdir(exist_ok=True, parents=True)
base = P("target/n9")


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


data = {}
for a in ["arm", "ia32"]:
    for case, byte in [("direct", 0xA0), ("ack", 0xA1)]:
        key = a + "-" + case
        f = base / (key + ".elf")
        digest = f.with_suffix(".elf.sha").read_text().strip()
        assert sha(f) == digest
        folder = P("target/n9-" + key)
        folder.mkdir(exist_ok=True)
        p = folder / "monitor.elf"
        shutil.copyfile(f, p)
        assert sha(p) == digest
        with p.open("rb") as stream:
            elf = board.ELFFile(stream)
            assert elf.elfclass == 32 and elf.header.e_machine == (
                "EM_ARM" if a == "arm" else "EM_386"
            )
        expected = board.message(0, board.stack(p, a)) if a == "arm" else b""
        expected += bytes([byte])
        with (
            board.device(folder.name, "monitor")
            if a == "arm"
            else board.pc("pipeline", p)
        ) as sock:
            sock.settimeout(18)
            rx = board.receive(sock, expected)
            assert rx == expected
        assert sha(p) == digest
        data[key] = dict(sha256=digest, uart=rx.hex(), sizes=measure(p, a))
        print(key, data[key])
(d / "boots.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")
