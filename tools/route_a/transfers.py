"""R14 release oracle and paired host / ARM link probes. Run at repo root."""

from concurrent.futures import ThreadPoolExecutor
import csv, io, shutil, subprocess as sp, tempfile, zipfile
from pathlib import Path
import stage as archive_stage
import os
import sys
from run import FLAGS, sections

BASE = "d0be399fdcff9b4dea97f3add5f52099c82d5b7d"
OUT = Path("results/2026-12-22-lifecycle")
if "--r15" in sys.argv:
    OUT = Path("results/2026-12-22-modules")
if os.getenv("ROUTE_R16"):
    OUT = archive_stage.OUT
TOOLS = Path("tools/route_a")
HOST = ["rustc", "--edition=2021", "-O"]


def compile_lib(w, flags, lib):
    sp.run(
        flags
        + [
            "--crate-name=tinkertoy_rs",
            "--crate-type=rlib",
            w / "src/lib.rs",
            "-o",
            lib,
        ],
        check=True,
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for old in [True, False]:
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            w = Path(tmp)
            if old:
                raw = sp.check_output(
                    [
                        "git",
                        "archive",
                        "--format=zip",
                        BASE,
                        "src",
                        TOOLS / "sampler.rs",
                    ]
                )
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    z.extractall(w)
            else:
                shutil.copytree("src", w / "src")
                shutil.copytree(
                    TOOLS, w / TOOLS, ignore=shutil.ignore_patterns("__pycache__")
                )
            shutil.copyfile(TOOLS / "lease_probe.rs", w / TOOLS / "lease_probe.rs")
            pool = ThreadPoolExecutor(4)
            jobs = []
            for flags, name in [(HOST, "host"), (FLAGS, "arm")]:
                lib = w / f"lib{name}.rlib"
                compile_lib(w, flags, lib)
                args = flags + ["--extern", f"tinkertoy_rs={lib}"]
                if not old and name == "host":
                    for program in ["model", "retirement"]:
                        exe = w / (program + ".exe")
                        sp.run(
                            args + [w / TOOLS / (program + ".rs"), "-o", exe],
                            check=True,
                        )
                        text = sp.check_output([exe], text=True)
                        if program == "retirement":
                            assert (
                                text
                                == Path(
                                    "results/2026-12-21-owners/retirement.csv"
                                ).read_text()
                            )
                        (OUT / (program + ".csv")).write_text(text, newline="\n")
                for mode in ["legacy"] if old else ["tagged", "single", "drain"]:
                    for q in ["shift", "ring"]:
                        cmd = args + [
                            w / TOOLS / "lease_probe.rs",
                            "--cfg",
                            mode,
                            "--cfg",
                            q,
                        ]
                        if name == "host":
                            exe = w / f"{mode}-{q}.exe"
                            sp.run(cmd + ["-o", exe], check=True)
                            jobs.append(pool.submit(sp.run, [exe], check=True))
                        else:
                            dest = w / f"{mode}-{q}.elf"
                            sp.run(
                                cmd + ["-Clto", "-Clink-arg=--entry=probe", "-o", dest],
                                check=True,
                            )
                            rows.append([mode, q, 65536, *sections(dest), int(not old)])
                            print(rows[-1], flush=True)
            pool.shutdown(wait=True)
            for job in jobs:
                job.result()
    with (OUT / "paired.csv").open("w", newline="") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(
            "mode,queue,host_words,flash_B,static_B,object_B,external_buffer_B".split(
                ","
            )
        )
        wr.writerows(rows)


if __name__ == "__main__":
    main()
