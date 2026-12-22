"""Link downstream crates from public APIs only. Run at repository root."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import stage as archive_stage
import os
import csv, itertools, subprocess as sp, tempfile
from run import FLAGS, sections
from transfers import HOST, compile_lib

OUT = Path("results/2026-12-22-modules")
if os.getenv("ROUTE_R16"):
    OUT = archive_stage.OUT
SRC = Path("tools/route_a/modules")
names = ["table", "fixed", "scan", "fifo", "pool"]


def assembly(bits, q, p):
    r, t, s, f, b = bits
    sel = [
        "table::Sparse" if r else "tinkertoy_rs::events::Registry<3>",
        "fixed::Fixed" if t else "Dynamic",
        "scan::Scan" if s else "tinkertoy_rs::scheduler::Multi<2,4,true>",
        f"fifo::Circular<Job,{q}>" if f else "tinkertoy_rs::request::Shift<Job>",
        f"pool::Bitmap<{p}>" if b else "Slots",
    ]
    reg, ctrl, sched, fifo, buf = sel
    return f"""type Input=Inbox<{reg},{fifo},{buf}>;
type Control={ctrl}<{sched}>;
#[cfg(not(target_os="none"))]const QUEUE:usize={q};
#[cfg(not(target_os="none"))]const POOL:usize={p};
"""


def build(flags, folder):
    folder.mkdir()
    lib = folder / "libtinkertoy_rs.rlib"
    compile_lib(Path("."), flags, lib)
    base = flags + ["-Dwarnings", "--extern", f"tinkertoy_rs={lib}", "-L", folder]
    for name in names:
        sp.run(
            base + ["--crate-type=rlib", SRC / (name + ".rs"), "--out-dir", folder],
            check=True,
        )
    return base


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp)
        host = build(HOST, root / "host")
        diff = root / "diff.exe"
        sp.run(
            host
            + [
                "--extern",
                f"scan={root/'host/libscan.rlib'}",
                SRC / "differential.rs",
                "-o",
                diff,
            ],
            check=True,
        )
        (OUT / "scheduler.csv").write_text(
            sp.check_output([diff], text=True), newline="\n"
        )
        arm = build(FLAGS, root / "arm")

        def test(item):
            bits, q, p = item
            stem = "".join(map(str, bits))
            path = root / f"{stem}-{q}-{p}"
            src = path.with_suffix(".rs")
            src.write_text(assembly(bits, q, p))
            env = dict(os.environ, ASSEMBLY=str(src.resolve()))
            for kind, base in [("host", host), ("arm", arm)]:
                args = base + [SRC / "probe.rs"]
                for name, on in zip(names, bits):
                    if on:
                        args += ["--extern", f"{name}={root/kind/('lib'+name+'.rlib')}"]
                if kind == "arm":
                    args += ["-Clto", "-Clink-arg=--entry=probe"]
                binary = path.with_suffix(".exe" if kind == "host" else ".elf")
                sp.run(args + ["-o", binary], check=True, env=env)
                if kind == "host":
                    digest = int(sp.check_output([binary]))
            row = [*bits, q, p, 7**5, digest, *sections(binary)]
            print(row, flush=True)
            return row

        cases = [(b, 2, 2) for b in itertools.product([0, 1], repeat=5)]
        cases += [((1, 1, 1, 1, 1), q, p) for q, p in [(1, 2), (2, 1), (1, 1)]]
        with ThreadPoolExecutor(3) as workers:
            rows = list(workers.map(test, cases))
        assert len(set(row[8] for row in rows[:32])) == 1
        assert len(set(row[8] for row in rows)) == 3
        with (OUT / "modules.csv").open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                names
                + [
                    "queue_slots",
                    "pool_slots",
                    "words",
                    "digest",
                    "flash_B",
                    "static_B",
                    "object_B",
                ]
            )
            w.writerows(rows)


if __name__ == "__main__":
    main()
