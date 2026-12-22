"""Use pinned P1 images and exactly the same footprint definitions for P2."""

import csv, io, json
from ia32_abi import vector_count
from pathlib import Path
import sys
import subprocess as sp
import p1

BASE = "a8592225f04f4407f09c362520fbcd2f5a72cc42"
OUT = Path("results/architecture-p2")


def controlled(write):
    assert vector_count(bytes.fromhex("0f57c0 d9e8")) == 2
    roots = [p1.OUT / "after/ia32", OUT / "p1-lto", OUT / "after/ia32"]
    policies = [json.loads((p / "policies.json").read_bytes()) for p in roots]
    assert policies[0] == policies[1] == policies[2]
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(["image", "build", "file_B", "loaded_B", "text_B", "fp_simd", "sha256"])
    deltas = io.StringIO()
    dw = csv.writer(deltas, lineterminator="\n")
    dw.writerow(
        [
            "image",
            "metric",
            "p1_original_B",
            "p1_lto_B",
            "p2_lto_B",
            "flags_delta_B",
            "refactor_delta_B",
        ]
    )
    for name in p1.PC:
        rows = []
        for root, label in zip(roots, ["P1", "P1-LTO", "P2"]):
            image = root / (name + ".elf")
            raw = image.read_bytes()
            elf = p1.ELFFile(io.BytesIO(raw))
            code = elf.get_section_by_name(".text").data()
            hits = vector_count(code)
            if label != "P1":
                assert hits == 0, (image, hits)
            loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
            sizes = [sum(s[k] for s in loads) for k in ("p_filesz", "p_memsz")]
            rows.append(sizes)
            w.writerow([name, label, *sizes, len(code), hits, p1.digest(raw)])
        for k, (a, b, c) in zip(("file", "loaded"), zip(*rows)):
            dw.writerow([name, k, a, b, c, b - a, c - b])
    for path, buf in [(OUT / "ia32-abi.csv", stream), (OUT / "controlled.csv", deltas)]:
        if write:
            path.write_text(buf.getvalue(), encoding="utf8", newline="\n")
        assert path.read_text(encoding="utf8") == buf.getvalue()
    print("PASS IA-32 full .text scan, 14 controlled images, 7 historical controls")


def run(write):
    p1.compare(False)
    if not write:
        controlled(False)
    old = p1.OUT / "after"
    if write:
        pinned = sp.check_output(
            ["git", "show", BASE + ":" + str((p1.OUT / "images.json").as_posix())]
        )
        assert json.loads(pinned) == json.loads((p1.OUT / "images.json").read_bytes())
        p1.capture(OUT, BASE, True)
        controlled(True)
    env, prev = [
        json.loads((folder / "environment.json").read_bytes())
        for folder in (OUT, p1.OUT)
    ]
    for field in ("rustc", "cargo"):
        assert env[field] == prev[field], field
    p1.compare(write, OUT, BASE, old, ("p1_B", "p2_B"))
    for image in (OUT / "after").rglob("*.elf"):
        with image.open("rb") as f:
            elf = p1.ELFFile(f)
            symbols = {
                s.name
                for s in elf.get_section_by_name(".symtab").iter_symbols()
                if s["st_shndx"] != "SHN_UNDEF"
            }
            required = (
                {"_start", "setup", "route", "vectors"}
                if image.parent.name == "ia32"
                else {"reset", "boot", "switch", "handle"}
            )
            assert required <= symbols, (image, required - symbols)
    print("P2 PASS: 20 image entry points, pinned baseline, toolchain, heaps and sizes")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
