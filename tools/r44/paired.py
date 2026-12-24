"""Rebuild unchanged customer input on R43 with its original two-slot layout."""

from pathlib import Path
import hashlib, sys, tempfile, subprocess as sp, io
from clients import boot
from audit44 import OUT, table, read
from replay import BASE

sys.path.insert(0, "sdk")
import kit
from elftools.elf.elffile import ELFFile


def main(d):
    kit.export(d)
    kit.ROOT = d
    kit.LIB = d / "src/foundation"
    for f in sp.check_output(
        ["git", "ls-tree", "--name-only", "-r", BASE, "src/foundation"], text=True
    ).splitlines():
        (d / f).write_bytes(sp.check_output(["git", "show", BASE + ":" + f]))
    rows = []
    for r in read(OUT / "samples.csv"):
        case = r["case"]
        if case not in ("hello", "dual"):
            continue
        arch = r["arch"]
        for k, (t, b, ld) in kit.TARGETS.items():
            kit.TARGETS[k] = (
                t,
                b,
                d / ("board.ld" if k == "arm" else "platforms/ia32/link.ld"),
            )
        raw = kit.candidate(
            Path("downstream", case, "src/lib.rs"), arch, "threads", False, []
        )
        elf = d / (case + arch + ".elf")
        elf.write_bytes(raw)
        trace = boot(arch, elf).decode()
        assert " ".join(trace.split()) == r["trace"]
        e = ELFFile(io.BytesIO(raw))
        secs = [s for s in e.iter_sections() if s["sh_flags"] & 2]
        init = sum(s["sh_size"] for s in secs if s["sh_type"] != "SHT_NOBITS")
        writable = sum(s["sh_size"] for s in secs if s["sh_flags"] & 1)
        rows.append(
            [
                arch,
                case,
                r["trace"],
                init,
                r["initialized"],
                int(r["initialized"]) - init,
                writable,
                r["writable"],
                int(r["writable"]) - writable,
                hashlib.sha256(raw).hexdigest(),
                r["sha256"],
            ]
        )
        print(rows[-1], flush=True)
    table(
        "paired.csv",
        "arch case trace r43_initialized r44_initialized delta_initialized r43_writable r44_writable delta_writable r43_sha256 r44_sha256",
        rows,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp) / "old")
