"""R12 review gates (pass --r13 for the ownership archive). Run from the repository root with Python assertions enabled."""

from pathlib import Path
import csv
import hashlib
import json
import re
import zipfile

import sys
import machine

OUT = machine.OUT
TRUSTED = {
    "examples/board/machine.rs",
    "examples/board/arena.rs",
    "ia32/machine.rs",
    "ia32/pc.rs",
    # Separate diagnostic images.
    "examples/firmware.rs",
    "ia32/kernel.rs",
}


def sources():
    for name in (
        "src/lib.rs",
        "examples/board/applications.rs",
        "examples/board/services.rs",
        "ia32/app_events.rs",
        "ia32/app_gateway.rs",
        "ia32/app_lifecycle.rs",
        "ia32/policies.rs",
    ):
        assert "#![forbid(unsafe_code)]" in Path(name).read_text(encoding="utf8"), name
    if "--r13" in sys.argv or "--r14" in sys.argv:
        assert (
            "#![forbid(unsafe_code)]" in Path("examples/board/assembly.rs").read_text()
        )
    # Conservative change detector, including comments. Rustc enforces the lint.
    for root in ("src", "examples", "ia32"):
        for path in Path(root).rglob("*.rs"):
            if path.as_posix() not in TRUSTED:
                assert not re.search(
                    r"\b(unsafe|asm|global_asm)\b", path.read_text(encoding="utf8")
                ), path
    print("Machine source inventory PASS")


def measurements():
    machine.main("verify")
    stages = {}
    for stage, folder in [("before", "lifecycle-before"), ("after", "lifecycle")]:
        root = OUT / folder
        rows = json.loads((root / "arm.json").read_bytes())
        assert set(rows) == set(machine.FEATURES) - {"sensor", "actuator", "gateway"}
        with zipfile.ZipFile(OUT / (stage + ".zip")) as z:
            for name, item in rows.items():
                elf = z.read(name + ".elf")
                assert hashlib.sha256(elf).hexdigest() == item["sha256"], name
                assert (root / (name + ".elf")).read_bytes() == elf
                assert (
                    hashlib.sha256((root / (name + ".ram")).read_bytes()).hexdigest()
                    == item["ram_sha256"]
                )
                assert machine.row(name + ".elf", elf)[2:5] == [
                    item["flash"],
                    item["static_ram"],
                    item["stacks"],
                ]
            for name in ("monitor", "actuator", "gateway"):
                meta = json.loads(z.read(name + "/meta.json"))
                trace = machine.replay(meta, z.read(name + "/changes.bin"))
                print(stage, name, trace["witness"]["irq"])
        stages[stage] = rows
    for name, old in stages["before"].items():
        new = stages["after"][name]
        for field in ("features", "static_ram", "stacks", "heap"):
            assert old.get(field) == new.get(field), (name, field)
        print(name, old["kernel"], new["kernel"], old["users"], new["users"])
    print("Matched lifecycle PASS")


def contracts():
    # Keep behavior comparisons separate from firmware sizes and ELF hashes.
    for directory, original, files in [
        (
            "identity",
            "route-a",
            (
                ("matrix", "shared")
                if ("--r13" in sys.argv or "--r14" in sys.argv)
                else ("matrix", "shared", "arm")
            ),
        ),
        (
            "routing",
            "routing",
            (
                ("contracts", "edits", "rules", "qemu")
                if ("--r13" in sys.argv or "--r14" in sys.argv)
                else ("contracts", "edits", "rules", "uniform", "qemu")
            ),
        ),
    ]:
        baseline = OUT.parent / ("2026-12-21-" + original)
        for stem in files:
            name = stem + ".csv"
            assert (OUT / directory / name).read_text(encoding="utf8") == (
                baseline / name
            ).read_text(encoding="utf8"), name

    def policy_rows(folder):
        with (folder / "policies.csv").open(encoding="utf8") as f:
            return [
                {
                    key: value
                    for key, value in row.items()
                    if key not in ("flash_B", "sha256")
                    and not (
                        key == "object_B"
                        and ("--r13" in sys.argv or "--r14" in sys.argv)
                    )
                }
                for row in csv.DictReader(f)
            ]

    rows = policy_rows(OUT / "routing")
    assert len(rows) == 22 and rows == policy_rows(OUT.parent / "2026-12-21-routing")
    assert sum(row["comparison"] == "identical" for row in rows) == 16
    assert sum(row["comparison"] == "rejected" for row in rows) == 6
    print("R10/R11 and routing contracts PASS")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("checks require assertions")
    sources()
    measurements()
    contracts()
