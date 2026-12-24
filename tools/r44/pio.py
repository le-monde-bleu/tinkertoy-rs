"""Software device and synchronous cost controls, not B-profile releases."""

from pathlib import Path
from clients import boot
import io, hashlib, tempfile
from certificate import ELFFile, require
from scenario_image import build
from audit44 import table

D = Path("tools/r44")


def sources():
    s = (D / "copy.rs").read_text()
    return {
        "direct": s.replace("STAGED: bool = true", "STAGED: bool = false"),
        "staged": s,
        "channel": (D / "channel.rs").read_text(),
    }


def run():
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "probe.rs"
        elf = source.with_suffix(".elf")
        variants = sources()
        require(variants["direct"] != variants["staged"], "identical controls")
        for mode, body in variants.items():
            source.write_text(body, newline="\n")
            for arch in ("arm", "ia32"):
                elf = Path(tmp) / (mode + arch + ".elf")
                build(source, arch, elf)
                trace = boot(arch, elf).decode().split()
                print(mode, arch, trace, flush=True)
                require(
                    trace
                    == (
                        "STOP REUSE LATE LOST DONE"
                        if mode == "channel"
                        else "COPY32 DONE"
                    ).split(),
                    "probe",
                )
                raw = elf.read_bytes()
                e = ELFFile(io.BytesIO(raw))
                sections = [s for s in e.iter_sections() if s["sh_flags"] & 2]
                rows.append(
                    [
                        mode,
                        arch,
                        " ".join(trace),
                        sum(
                            s["sh_size"]
                            for s in sections
                            if s["sh_type"] != "SHT_NOBITS"
                        ),
                        sum(s["sh_size"] for s in sections if s["sh_flags"] & 1),
                        hashlib.sha256(body.encode()).hexdigest(),
                        hashlib.sha256(raw).hexdigest(),
                    ]
                )
    table("pio.csv", "mode arch trace initialized writable source sha256", rows)


if __name__ == "__main__":
    run()
