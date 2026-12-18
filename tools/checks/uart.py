"""Exercise archived R0 / R9 Rust firmware, or verify the recorded UART trials."""

import os, shutil, sys, tempfile
from pathlib import Path
from zipfile import ZipFile
from run import ROOT, OUT, tr
import uart_trials as u


def collect(stage):
    out = OUT / f"uart-{stage}"
    qemu = next((ROOT / "target").glob("xpack-qemu-*/bin"), None)
    if qemu:
        os.environ["PATH"] = str(qemu) + os.pathsep + os.environ["PATH"]
    with tempfile.TemporaryDirectory(dir=ROOT / "target") as tmp:
        try:
            os.chdir(tmp)
            for name in ("tools/trace_sp.rs", "results/2026-12-18-ia32/summary.json"):
                Path(name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, name)
            Path("target").mkdir()
            tr.build()
            with ZipFile(OUT / f"{stage}-arm.zip") as z:
                for role in ("monitor", "actuator", "gateway"):
                    z.extract(role + ".elf", "target/rust")
            for case, (_, n) in u.CASES.items():
                for i in range(n):
                    u.one(Path("runs") / f"rust-{case}-{i}", "rust", case, i)
            u.pack(Path("runs"), Path("trial"))
            assert all(row["result"] == "pass" for row in u.report(Path("trial")))
            out.mkdir(exist_ok=True)
            for p in Path("trial").iterdir():
                shutil.copyfile(p, out / p.name)
        finally:
            os.chdir(ROOT)


def verify():
    for stage in ("R0", "R9", "delay"):
        folder = OUT / f"uart-{stage}"
        with ZipFile(folder / "uart.zip") as z, ZipFile(
            OUT / ("R0-arm.zip" if stage == "R0" else "R9-arm.zip")
        ) as firmware:
            for role in ("monitor", "actuator", "gateway"):
                assert z.read("rust-" + role + ".elf") == firmware.read(role + ".elf")
        rows = u.report(folder)
        failures = [r for r in rows if r["result"] != "pass"]
        assert len(rows) == 20
        if stage == "delay":
            assert [(r["name"], r["result"]) for r in failures] == [
                ("rust-burst-2", "boot-flush")
            ]
            print(failures)
        else:
            assert not failures


if __name__ == "__main__":
    u.VERSIONS = ("rust",)
    if len(sys.argv) == 1:
        verify()
    else:
        for stage in sys.argv[1:]:
            assert stage in ("R0", "R9")
            collect(stage)
