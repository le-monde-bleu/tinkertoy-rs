"""From repo root: python tools/route_a/machine.py before|after|verify [--r13|--r14]."""

import csv, hashlib, io, json, shutil, subprocess as sp, sys, tempfile, zipfile
from pathlib import Path
import stage as archive_stage
import os

sys.path.insert(0, "tools")
from measure import ELFFile
from active_report import replay
import active_trace

BASE = "3412d7ead9316d9bf6d3d2fb01d83d6e97281a76"
OUT = Path("results/2026-12-21-machine")
if "--r13" in sys.argv:
    BASE = "49bf8d882273fdcdc65bcfc5ed3ab1dc2d2ee5d8"
    OUT = Path("results/2026-12-21-owners")
if "--r14" in sys.argv:
    BASE = "d0be399fdcff9b4dea97f3add5f52099c82d5b7d"
    OUT = Path("results/2026-12-22-lifecycle")
if "--r15" in sys.argv:
    OUT = Path("results/2026-12-22-modules")
    BASE = "1f486386ddf18d121fe1a99f0b6b36ebf534d5a2"
if os.getenv("ROUTE_R16"):
    OUT = archive_stage.OUT
    BASE = archive_stage.BASE
ARM = "thumbv7m-none-eabi"
FEATURES = dict(
    sensor="",
    actuator="",
    gateway="",
    full="",
    trim="clockless",
    fifo="fifo-arm",
    flat="flat-arm",
    dynamic="dynamic-arm,clockless",
    retained="retain-arm,clockless",
)
PC = "kernel monitor actuator gateway lifecycle dynamic retained".split()
FILES = [
    "Cargo.toml",
    "Cargo.lock",
    "board.ld",
    "src",
    "examples",
    "ia32",
    "tools/ia32.py",
]


def build(stage, dest):
    if os.getenv("ROUTE_R16") and stage == "before":
        assert BASE == archive_stage.BASE
        (OUT / "baseline.txt").write_text(BASE + "\n")
    with tempfile.TemporaryDirectory(dir="target") as folder:
        wd = Path(folder)
        if stage == "before":
            old_files = (
                [*FILES[:4], "platforms", "apps", "tools/ia32.py"]
                if OUT == archive_stage.R21
                else FILES
            )
            raw = sp.check_output(["git", "archive", "--format=zip", BASE, *old_files])
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                z.extractall(wd)
        else:
            for name in [*FILES[:4], "platforms", "apps", "tools/ia32.py"]:
                dst = wd / name
                dst.parent.mkdir(exist_ok=True, parents=True)
                if Path(name).is_dir():
                    shutil.copytree(name, dst)
                else:
                    shutil.copyfile(name, dst)
        for name, features in FEATURES.items():
            example = name if name in ("sensor", "actuator", "gateway") else "lifecycle"
            cmd = [
                "cargo",
                "rustc",
                "--offline",
                "--release",
                "--target",
                ARM,
                "--example",
                example,
            ]
            if features:
                cmd += ["--features", features]
            sp.run(cmd + ["--", "-C", "link-arg=-Tboard.ld"], cwd=wd, check=True)
            role = "monitor" if name == "sensor" else name
            shutil.copyfile(
                wd / "target" / ARM / "release/examples" / example,
                dest / (role + ".elf"),
            )
        # Use the existing, hash-checked BIOS and v86 dependency for an offline build.
        for name in ("seabios.bin", "node_modules/v86/build/v86.wasm"):
            path = Path("target/ia32") / name
            (wd / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, wd / path)
        if os.getenv("ROUTE_R23"):
            # R21 embedded an 85-byte absolute build path in panic locations.
            # Keep its byte budget on both sides without embedding the host path.
            script = wd / "tools/ia32.py"
            source = script.read_text(encoding="utf8")
            needle = 'flags = [\n    "rustc",'
            assert source.count(needle) == 1
            virtual = "T:/paper/r23/".ljust(85, "_")
            flag = "--remap-path-prefix=" + str(wd.resolve()) + "=" + virtual
            script.write_text(
                source.replace(needle, needle + "\n    " + repr(flag) + ","),
                encoding="utf8",
            )
        sp.run([sys.executable, "tools/ia32.py", "--build"], cwd=wd, check=True)
        for name in PC:
            shutil.copyfile(
                wd / "target/ia32" / (name + ".elf"), dest / ("pc-" + name + ".elf")
            )


def row(file, data):
    elf = ELFFile(io.BytesIO(data))
    if file.startswith("pc-"):
        loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        return [
            "ia32",
            file[3:-4],
            sum(s["p_filesz"] for s in loads),
            sum(s["p_memsz"] for s in loads),
            "",
            hashlib.sha256(data).hexdigest(),
        ]
    sections = [s for s in elf.iter_sections() if s["sh_flags"] & 2]
    flash = sum(s.data_size for s in sections if s["sh_type"] != "SHT_NOBITS")
    ram = sum(
        s.data_size for s in sections if s["sh_flags"] & 1 and s.name != ".stacks"
    )
    stacks = elf.get_section_by_name(".stacks")
    assert stacks["sh_addr"] + stacks.data_size <= 0x20001800
    return [
        "arm",
        file[:-4],
        flash,
        ram,
        stacks.data_size,
        hashlib.sha256(data).hexdigest(),
    ]


def summarize(stage):
    with zipfile.ZipFile(OUT / (stage + ".zip")) as archive:
        images = {p: archive.read(p) for p in archive.namelist() if p.endswith(".elf")}
        expected = {"pc-" + name + ".elf" for name in PC}
        expected.update(
            ("monitor" if name == "sensor" else name) + ".elf" for name in FEATURES
        )
        assert set(images) == expected
        rows = [row(k, v) for k, v in sorted(images.items())]
        peaks = []
        for folder in ("monitor", "actuator", "gateway"):
            meta = json.loads(archive.read(folder + "/meta.json"))
            assert meta["sha256"] == hashlib.sha256(images[folder + ".elf"]).hexdigest()
            data = replay(meta, archive.read(folder + "/changes.bin"))
            peaks.append([folder, data["kernel"], data["user"], data["joint"]])
        return rows, peaks


def main(stage):
    if not __debug__:
        raise RuntimeError("checks require assertions")
    if stage in ("before", "after"):
        OUT.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            # QEMU's Windows plugin and pmemsave need ASCII relative paths.
            dest = Path("target") / Path(tmp).name
            build(stage, dest)
            if not active_trace.DLL.exists():
                active_trace.build()
            for role in ("monitor", "actuator", "gateway"):
                active_trace.run("rust", role, dest / role, True, dest.name)
            with zipfile.ZipFile(
                OUT / (stage + ".zip"), "w", zipfile.ZIP_DEFLATED
            ) as z:
                for f in sorted(dest.rglob("*")):
                    if f.is_file() and f.suffix in (".elf", ".json", ".bin"):
                        z.write(f, f.relative_to(dest))
        print(stage, summarize(stage)[1], flush=True)
        if stage == "before":
            return
    else:
        assert stage == "verify"
    results = {key: summarize(key) for key in ("before", "after")}
    for kind, header in enumerate(
        [
            "arch,role,file_B,static_or_loaded_B,stacks_B,sha256",
            "role,active_kernel_B,sum_user_peaks_B,joint_B",
        ]
    ):
        stream = io.StringIO()
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["stage", *header.split(",")])
        for key in ("before", "after"):
            for r in results[key][kind]:
                writer.writerow([key, *r])
        path = OUT / ("images.csv", "active.csv")[kind]
        if stage == "after":
            path.write_text(stream.getvalue(), newline="\n")
        assert path.read_text() == stream.getvalue()
    print("ELFs and SP replay PASS")


if __name__ == "__main__":
    main(sys.argv[1])
