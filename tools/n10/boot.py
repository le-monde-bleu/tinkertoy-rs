"""Run an already-linked ELF, without relying on its package name."""

from pathlib import Path as P
import hashlib, sys, shutil, os, json

sys.path[:0] = [
    "tools",
    "tools/route_a",
    "tools/paper",
    "sdk",
    os.getenv("N9_EMU", "../tinkertoy-rs-native/.emu"),
]
import platform20 as board
from compare23 import measure

assert __debug__


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(a, src, case):
    dest = P("target/n10") / case / a / "monitor.elf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    assert sha(src) == sha(dest)
    with dest.open("rb") as stream:
        f = board.ELFFile(stream)
        sections = {s.name: s.data_size for s in f.iter_sections() if s["sh_flags"] & 2}
        assert f.header.e_machine == ("EM_ARM" if a == "arm" else "EM_386")
    history = []
    with (
        board.device(dest.parent.relative_to("target").as_posix(), "monitor")
        if a == "arm"
        else board.pc("pipeline", dest)
    ) as sock:
        sock.settimeout(15)
        for request, answer in [
            (None, 0x73),
            (29, 0xA1),
            (28, 0xA0),
            (30, 0xA0),
            (29, 0xA1),
        ]:
            if request != None:
                sock.sendall(bytes([request]))
            rx = board.receive(sock, bytes([answer]))
            assert rx == bytes([answer])
            history.append([request, rx.hex()])
    assert sha(src) == sha(dest)
    return dict(
        sha=sha(src), history=history, sections=sections, sizes=measure(dest, a)
    )


if __name__ == "__main__":
    for arch, t in [("arm", "thumbv7m-none-eabi"), ("ia32", "i686-unknown-linux-gnu")]:
        print(
            arch,
            run(arch, P("examples/n10/water/target") / t / "release/water", "example"),
            flush=True,
        )
