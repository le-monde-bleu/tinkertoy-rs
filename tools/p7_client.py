"""End-to-end acceptance of a downstream event system."""
from pathlib import Path
import json
import shutil
import sys

from board import device, message, receive
from system_build import ARM, PC, build
from p1 import digest, metrics, ELFFile
from ia32_abi import vector_count

OUT = Path("results/architecture-p7/client")


def exchanges():
    # Invalid magic, unknown opcode, out-of-range sample before a valid request.
    for x in (0, 79, 80, 125, 30):
        yield (bytes(8), message(39, x), message(40, 126), message(40, x)), (
            (message(42, x) if x >= 80 else b"") + message(41, x)
        )


def verify_isolated(folder):
    # Cargo changes symbol hashes with the workspace. Only non-loaded
    # symbol strings may differ, including when the checkout path changes.
    import io

    def normalized(path):
        raw = bytearray(path.read_bytes())
        elf = ELFFile(io.BytesIO(raw))
        strings = elf.get_section_by_name(".strtab")
        assert not strings["sh_flags"] & 2
        lo = strings["sh_offset"]
        hi = lo + strings.data_size
        for segment in elf.iter_segments():
            if segment["p_type"] == "PT_LOAD":
                start = segment["p_offset"]
                assert start >= hi or start + segment["p_filesz"] <= lo
        raw[lo:hi] = bytes(hi - lo)
        return raw

    assert normalized(folder / "thermal.elf") == normalized(folder / "isolated.elf")


def run(write):
    for target, version in [(ARM, "thermal"), (PC, "ia32")]:
        folder = OUT / version
        image = folder / "thermal.elf"
        if write:
            build("thermal", target, lint=True)
            binary = build("thermal", target)
            tmp = Path("target", version, image.name)
            tmp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(binary, tmp)
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tmp, image)
            trace = []
            with device(version, "thermal") as sock:
                sock.settimeout(20)
                receive(sock, message(15)[:4])
                base = b""
                while len(base) < 4:
                    part = sock.recv(4 - len(base))
                    if not part:
                        raise EOFError()
                    base += part
                for packets, expected in exchanges():
                    for packet in packets:
                        sock.sendall(packet)
                    trace.append([b"".join(packets).hex(), receive(sock, expected).hex()])
            if target == ARM:
                shutil.copyfile(tmp.with_suffix(".ram"), image.with_suffix(".ram"))
        if target == PC:
            with image.open("rb") as f:
                assert not vector_count(ELFFile(f).get_section_by_name(".text").data())
        if not write:
            verify_isolated(folder)
        record = folder / "record.json"
        files = [image] + ([image.with_suffix(".ram")] if target == ARM else [])
        if write:
            record.write_text(json.dumps(dict(trace=trace, sizes=metrics(image),
                hashes=[digest(p.read_bytes()) for p in files]), indent=2) + "\n", newline="\n")
        data = json.loads(record.read_bytes())
        assert data["hashes"] == [digest(p.read_bytes()) for p in files]
        assert data["sizes"] == metrics(image)
        assert data["trace"] == [[b"".join(p).hex(), r.hex()] for p, r in exchanges()]
        print("PASS thermal", target, data["sizes"])


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("capture or check")
    run(sys.argv[1] == "capture")
