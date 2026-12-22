"""Replay the IA-32 monitor ablation on archived ELFs."""

import csv
import hashlib
import io
import sys
from pathlib import Path
from p1 import ELFFile
from ia32_abi import vector_count

root = Path("results/architecture-p5")
folder = root / "diagnosis"


def run(write):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        ["stage", "file_B", "text_B", "rodata_B", "core_fmt_functions", "sha256"]
    )
    for stage in ("initial", "shift", "final"):
        p = (
            folder / (stage + ".elf")
            if stage != "final"
            else root / "compact/ia32/monitor.elf"
        )
        data = p.read_bytes()
        elf = ELFFile(io.BytesIO(data))
        assert elf["e_machine"] == "EM_386"
        text = elf.get_section_by_name(".text")
        assert vector_count(text.data()) == 0
        size = sum(
            s["p_filesz"] for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"
        )
        fmt = [
            x
            for x in elf.get_section_by_name(".symtab").iter_symbols()
            if x["st_info"]["type"] == "STT_FUNC"
            and ("core..fmt" in x.name or "core3fmt" in x.name)
        ]
        writer.writerow(
            [
                stage,
                size,
                text.data_size,
                elf.get_section_by_name(".rodata").data_size,
                len(fmt),
                hashlib.sha256(data).hexdigest(),
            ]
        )
    report = folder / "stages.csv"
    if write:
        report.write_text(stream.getvalue(), encoding="utf8", newline="\n")
    assert report.read_text() == stream.getvalue()
    print("PASS three IA-32 monitor stages")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check")
    run(sys.argv[1] == "capture")
