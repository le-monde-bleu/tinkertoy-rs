"""Separate boot MSP and active stack peaks for the six lifecycle images."""

import json, os, shutil, sys, tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from run import ROOT, OUT, tr, replay
from active_report import RECORD
from measure import ELFFile
from hashlib import sha256

ARCHIVE = OUT / "lifecycle.zip"
DIRS = {"R0": ROOT / "results/2026-12-18-opt/arm", "R9": OUT / "arm"}


def collect():
    qemu = next((ROOT / "target").glob("xpack-qemu-*/bin"), None)
    if qemu:
        os.environ["PATH"] = str(qemu) + os.pathsep + os.environ["PATH"]
    with tempfile.TemporaryDirectory(dir=ROOT / "target") as tmp:
        try:
            os.chdir(tmp)
            for name in ("tools/trace_sp.rs", "results/2026-12-18-ia32/summary.json"):
                Path(name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, name)
            Path("target/rust").mkdir(parents=True)
            tr.build()
            with ZipFile("runs.zip", "w", ZIP_DEFLATED) as z:
                for stage, folder in DIRS.items():
                    for image in sorted(folder.glob("*.elf")):
                        shutil.copyfile(image, "target/rust/lifecycle.elf")
                        d = Path(stage, image.stem)
                        tr.run("rust", "lifecycle", d, True)
                        for file in ("meta.json", "changes.bin"):
                            z.write(d / file)
            Path("runs.zip").replace(ARCHIVE)
        finally:
            os.chdir(ROOT)


def verify():
    rows = {}
    with ZipFile(ARCHIVE) as z:
        for stage, folder in DIRS.items():
            for name, stats in json.loads((folder / "arm.json").read_text()).items():
                image = folder / (name + ".elf")
                path = f"{stage}/{name}/"
                raw = z.read(path + "changes.bin")
                m = json.loads(z.read(path + "meta.json"))
                assert (
                    m["sha256"]
                    == stats["sha256"]
                    == sha256(image.read_bytes()).hexdigest()
                )
                a = replay(m, raw)
                top = sum(m["stacks"]["irq"])
                peak = 0
                with image.open("rb") as f:
                    sym = ELFFile(f).get_section_by_name(".symtab")
                    funcs = [
                        (s["st_value"] & ~1, s["st_size"], s.name)
                        for s in sym.iter_symbols()
                        if s["st_info"]["type"] == "STT_FUNC"
                    ]
                path = []
                for seq, prev, _, _, msp, _, _ in RECORD.iter_unpack(raw[:-8]):
                    if seq >= a["first"]:
                        break
                    if top - 2048 < msp < top - peak:
                        peak = top - msp
                        fn = next(
                            (n for lo, size, n in funcs if lo <= prev < lo + size), "?"
                        )
                        path.append([peak, hex(prev), fn])
                row = dict(
                    boot=peak,
                    active=a["kernel"],
                    user=a["user"],
                    water=stats["kernel"],
                    instructions=m["instructions"],
                    path=path,
                )
                rows.setdefault(name, {})[stage] = row
                print(stage, name, peak, a["kernel"], a["user"], stats["kernel"])
    result = OUT / "lifecycle.json"
    if "--write" in sys.argv:
        result.write_text(json.dumps(rows, indent=2) + "\n")
    assert json.loads(result.read_text()) == rows


if __name__ == "__main__":
    if "--write" in sys.argv:
        collect()
    verify()
