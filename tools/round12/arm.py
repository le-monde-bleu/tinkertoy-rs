"""Build and exercise identical lifecycle workloads on the 8 KiB board."""

import sys, struct, subprocess as sp, shutil, json, hashlib
import zipfile
from pathlib import Path
import os

sys.path.insert(0, "tools")
from board import device, receive
from measure import BASE, ELFFile, report

root = Path("target/round12")
root.mkdir(exist_ok=True)
out = Path(
    "results/2026-12-18-safe/arm"
    if "--safe" in sys.argv
    else (
        "results/2026-12-18-opt/arm"
        if "--opt" in sys.argv
        else "results/2026-12-19-checks/arm"
    )
)
r15 = "--r15" in sys.argv or "--r15-before" in sys.argv
r14 = r15 or "--r14" in sys.argv or "--r14-before" in sys.argv
before = (
    "--r15-before" in sys.argv
    or "--r14-before" in sys.argv
    or "--r12-before" in sys.argv
    or "--r13-before" in sys.argv
)
owners = "--r13" in sys.argv or "--r13-before" in sys.argv
if r14 or before or owners or "--r12" in sys.argv:
    out = Path(
        "results/2026-12-22-modules"
        if r15
        else (
            "results/2026-12-22-lifecycle"
            if r14
            else "results/2026-12-21-owners" if owners else "results/2026-12-21-machine"
        )
    ) / ("lifecycle-before" if before else "lifecycle")
    if r15 and os.getenv("ROUTE_R16"):
        from route_a.stage import OUT
        out = OUT / out.name
    if "--write" in sys.argv:
        out.mkdir(parents=True, exist_ok=True)
rows = {}
for name, features in [
    ("full", ""),
    ("trim", "clockless"),
    ("fifo", "fifo-arm"),
    ("flat", "flat-arm"),
    ("dynamic", "dynamic-arm,clockless"),
    ("retained", "retain-arm,clockless"),
]:
    if "--offline" in sys.argv:
        if "--write" in sys.argv:
            raise ValueError("offline is read-only")
        image = out / (name + ".elf")
    elif before:
        image = root / (name + ".elf")
        with zipfile.ZipFile(out.parent / "before.zip") as archive:
            image.write_bytes(archive.read(image.name))
    else:
        cmd = [
            "cargo",
            "rustc",
            "--release",
            "--target",
            "thumbv7m-none-eabi",
            "--example",
            "lifecycle",
        ]
        if features:
            cmd += ["--features", features]
        sp.run(cmd + ["--", "-C", "link-arg=-Tboard.ld"], check=True)
        image = root / (name + ".elf")
        shutil.copyfile("target/thumbv7m-none-eabi/release/examples/lifecycle", image)
    if "--offline" not in sys.argv:
        with device("round12", name) as sock:
            receive(sock, b"start parent resume exit\n" * 6 + b"PASS\n")
    stats = report(image)
    ram = image.with_suffix(".ram").read_bytes()
    with image.open("rb") as stream:
        elf = ELFFile(stream)
        data = elf.get_section_by_name(".data")
        stats["flash"] += data.data_size if data else 0
        stacks = elf.get_section_by_name(".stacks")
        stats["stacks"] = stacks.data_size
        stats["gap_before_msp"] = 6144 - (stacks["sh_addr"] - BASE + stacks.data_size)
        assert (
            stats["kernel"] < 2048
            and max(stats["users"]) < 1024
            and stats["gap_before_msp"] >= 0
        )
        if name in ("dynamic", "retained"):
            sym = elf.get_section_by_name(".symtab").get_symbol_by_name("HEAP_RECORD")[
                0
            ]
            start = sym["st_value"] - BASE
            stats["heap"] = {}
            for i, label in enumerate(["empty", "drop", "after6", "swap"]):
                live, peak, calls, frees, fail = struct.unpack_from(
                    "<5I", ram, start + 20 * i
                )
                assert fail == 0 and 0 <= live <= peak <= 1024 and calls >= frees
                assert (live == 0) == (calls == frees)
                assert (live > 0) == (name == "retained" and i in (0, 2))
                stats["heap"][label] = [live, peak, calls, frees, fail]
    if "--write" in sys.argv:
        out.mkdir(exist_ok=True)
        (out / (name + ".ram")).write_bytes(ram)
        shutil.copyfile(image, out / image.name)
    stats["features"] = features
    stats["ram_sha256"] = hashlib.sha256(ram).hexdigest()
    rows[name] = stats
    print(name, stats, flush=True)
if "--write" in sys.argv:
    out.mkdir(exist_ok=True)
    (out / "arm.json").write_text(json.dumps(rows, indent=2) + "\n")
else:
    saved = json.loads((out / "arm.json").read_text())
    for name, item in rows.items():
        assert (
            hashlib.sha256((out / (name + ".ram")).read_bytes()).hexdigest()
            == saved[name]["ram_sha256"]
        )
        for k, v in item.items():
            if k != "ram_sha256":
                assert v == saved[name][k], (name, k, v, saved[name][k])
