"""R12 review gates (pass --r13 for the ownership archive). Run from the repository root with Python assertions enabled."""

from pathlib import Path
import csv
import hashlib
import io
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
    layouts = {}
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
                if name in ("dynamic", "retained"):
                    image = machine.ELFFile(io.BytesIO(elf))
                    symbols = list(image.get_section_by_name(".symtab").iter_symbols())
                    layouts[stage, name] = (
                        *[image.get_section_by_name(k).data_size for k in (".data", ".bss")],
                        *[sum(s["st_size"] for s in symbols if k in s.name)
                          for k in ("arena5STATE", "arena4DATA", "arena4BUSY")],
                    )
                if stage == "after" and Path("src/foundation/irq.rs").exists():
                    image = machine.ELFFile(io.BytesIO(elf))
                    gates = [s["st_size"] for s in image.get_section_by_name(".symtab").iter_symbols()
                             if "machine8DISPATCH" in s.name]
                    assert gates == [1], (name, gates)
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
            # R41 additionally tracks suspension independently of the scheduler. Keep exact field and ELF
            # checks for both, including unchanged usable arena and heap trace.
            if (field == "static_ram" and name in ("dynamic", "retained")
                    and Path("src/foundation/grant.rs").is_file()):
                assert layouts["before", name] == (188, 1264, 188, 1024, 0)
                assert layouts["after", name] == (104, 1352, 104, 1024, 1)
                assert (old[field], new[field]) == (1452, 1456)
            elif field == "static_ram" and name in ("full","trim","fifo","flat"):
                # The single-byte entry gate crosses an 8-byte alignment
                # boundary for trim, fifo and flat only. Verify its ELF size above.
                extra = 88 if name == "full" or Path("src/foundation/irq.rs").exists() else 80
                assert new[field] == old[field] + extra, (name,old,new)
            else:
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
    from stage import expected_event_ram, irq_event_ram

    expected = policy_rows(Path("results") / "2026-12-21-routing")
    for row in expected:
        # Controller-backed routes retain the 32-bit stack-domain counter.
        if row["comparison"] == "identical" and row["wire"].split(">")[0] in ("timer", "adc", "raw"):
            row["static_B"] = str(int(row["static_B"]) + 4)
        if extra := expected_event_ram(row) + irq_event_ram(row):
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
