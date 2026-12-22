"""Compare unnormalized PC panic locations with the final, normalized P4 images."""

import csv
from pathlib import Path
import io
import sys
from measure import ELFFile
from system_build import PC, build
from ia32_abi import vector_count

root = Path("results/architecture-p4")
out = root / "path-control"


def sections(raw):
    elf = ELFFile(io.BytesIO(raw))
    return {s.name: s for s in elf.iter_sections() if s["sh_flags"] & 2}


def run(write):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        ["image", "section", "p3_B", "unmapped_B", "p4_B", "normalization_delta_B"]
    )
    for role in ("monitor", "actuator", "gateway", "lifecycle", "dynamic", "retained"):
        feature = role if role in ("dynamic", "retained") else ""
        image = role + ".elf"
        if write:
            out.mkdir(exist_ok=True)
            binary = build(
                "lifecycle" if feature else role, PC, feature, normalize=False
            )
            (out / image).write_bytes(binary.read_bytes())
        p3, raw, final = [
            sections((d / image).read_bytes())
            for d in [
                root.parent / "architecture-p3/after/ia32",
                out,
                root / "after/ia32",
            ]
        ]
        assert p3.keys() == raw.keys() == final.keys()
        assert vector_count(raw[".text"].data()) == 0
        for section in sorted(final):
            a, b, c = [data[section].data_size for data in (p3, raw, final)]
            if section != ".rodata":
                assert b == c, (role, section, b, c)
            writer.writerow([role, section, a, b, c, c - b])
        for prefix in (b"common/pc", b"common\\pc"):
            assert prefix not in final[".rodata"].data()
        assert final[".rodata"].data_size < raw[".rodata"].data_size
    report = out / "sections.csv"
    if write:
        report.write_text(stream.getvalue(), encoding="utf8", newline="\n")
    assert report.read_text() == stream.getvalue()
    print("PASS six IA-32 path controls, code and writable section sizes unchanged")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
