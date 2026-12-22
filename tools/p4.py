"""Replay P3, then verify the independent P4 images and linked service selection."""

from pathlib import Path
import json
import subprocess as sp
import sys
import p1
import p3
from ia32_abi import check

BASE = "6d9075ecea77bd0b63fa785204cecf5ff82a8205"
OUT = Path("results/architecture-p4")
# Address-taken functions survive LTO. Revisit mangling on compiler upgrades.
MARKERS = {
    "monitor": "6events6reader",
    "actuator": "6events4open",
    "gateway": "11gateway_app10translator",
    "lifecycle": "6parent17h",
}


def run(write):
    p3.run(False)
    old = p3.OUT / "after"
    if write:
        pinned = sp.check_output(
            ["git", "show", BASE + ":results/architecture-p3/images.json"]
        )
        assert json.loads(pinned) == json.loads((p3.OUT / "images.json").read_bytes())
        p1.capture(OUT, BASE, True)
    env, prev = [
        json.loads((folder / "environment.json").read_bytes())
        for folder in (OUT, p3.OUT)
    ]
    for field in ("rustc", "cargo"):
        assert env[field] == prev[field], field
    p1.compare(write, OUT, BASE, old, ("p3_B", "p4_B"))
    check(OUT / "after/ia32")
    p3.acceptance(write, OUT, "P4", p3.OUT / "acceptance/ports")
    symbols(write, OUT, "P4")


def symbols(write, out, phase):
    rows = ["image,application,heap,arm_print"]

    for image in (out / "after").rglob("*.elf"):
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
            role = (
                "lifecycle"
                if image.parent.name == "lifecycle"
                or image.stem in ("dynamic", "retained")
                else image.stem
            )
            found = {
                r
                for r, marker in MARKERS.items()
                if any(marker in sym for sym in symbols)
            }
            assert found == (set() if role == "kernel" else {role}), (image, found)
            heap = image.stem in ("dynamic", "retained")
            for marker in ["kmalloc", "kfree"]:
                assert (marker in symbols) == heap, (image, marker)
            printing = image.parent.name not in ("ia32", "stack-exp")
            assert any("5print7service" in sym for sym in symbols) == printing, image
            rows.append(
                f"{image.relative_to(out / 'after').as_posix()},{role},{int(heap)},{int(printing)}"
            )
    assert len(rows) == 21
    report = "\n".join(rows[:1] + sorted(rows[1:])) + "\n"
    path = out / "symbols.csv"
    if write:
        path.write_text(report, encoding="utf8", newline="\n")
    assert path.read_text() == report
    print(
        f"{phase} PASS: 20 images, entry points, selected callbacks, heap and ARM print service"
    )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
