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
OWNERS = bool({"--r13", "--r14", "--r15"}.intersection(sys.argv))
TRUSTED = {
    "src/foundation/arm.rs",
    "src/foundation/pc_io.rs",
    "src/foundation/runtime.rs",
    "platforms/arm/board/machine.rs",
    "platforms/shared/arena.rs",
    "platforms/ia32/machine.rs",
    "platforms/ia32/pc.rs",
    # Separate diagnostic images.
    "platforms/arm/firmware.rs",
    "platforms/ia32/kernel.rs",
}


def sources():
    for name in (
        "src/lib.rs",
        "platforms/arm/board/applications.rs",
        "platforms/arm/board/services.rs",
        "platforms/ia32/app_events.rs",
        "platforms/ia32/app_gateway.rs",
        "platforms/ia32/app_lifecycle.rs",
        "platforms/ia32/policies.rs",
        "platforms/ia32/app_sampler.rs",
        "platforms/ia32/app_pipeline.rs",
        "platforms/shared/callbacks.rs",
        "platforms/shared/session.rs",
        *(
            str(p)
            for root in ("components", "apps")
            for p in Path(root).glob("*/src/lib.rs")
        ),
    ):
        assert "#![forbid(unsafe_code)]" in Path(name).read_text(encoding="utf8"), name
    if OWNERS:
        assert (
            "#![forbid(unsafe_code)]"
            in Path("platforms/arm/board/assembly.rs").read_text()
        )
    # Conservative change detector, including comments. Rustc enforces the lint.
    for root in ("src", "platforms", "apps", "components"):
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
            (("matrix", "shared") if OWNERS else ("matrix", "shared", "arm")),
        ),
        (
            "routing",
            "routing",
            (
                ("contracts", "edits", "rules", "qemu")
                if OWNERS
                else ("contracts", "edits", "rules", "uniform", "qemu")
            ),
        ),
    ]:
        baseline = Path("results") / ("2026-12-21-" + original)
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
                    and not (key == "object_B" and OWNERS)
                }
                for row in csv.DictReader(f)
            ]

    rows = policy_rows(OUT / "routing")
    from stage import expected_event_ram

    expected = policy_rows(Path("results") / "2026-12-21-routing")
    for row in expected:
        if extra := expected_event_ram(row):
            row["static_B"] = str(int(row["static_B"]) + extra)
    assert len(rows) == 22 and rows == expected
    assert sum(row["comparison"] == "identical" for row in rows) == 16
    assert sum(row["comparison"] == "rejected" for row in rows) == 6
    print("R10/R11 and routing contracts PASS")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("checks require assertions")
    sources()
    measurements()
    contracts()
