"""Compile upstream components and Rust profiles. Run at the repository root."""

import csv, io, hashlib, os, subprocess as sp, sys
from pathlib import Path

sys.path.insert(0, str(Path(".emu").resolve()))
from elftools.elf.elffile import ELFFile

src = Path("tools/assembly")
build = Path("target/assembly")
out = Path("results/2026-12-18-round12")
build.mkdir(parents=True, exist_ok=True)
files = {}


def record(name, head, rows):
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(head.split())
    w.writerows(rows)
    files[name + ".csv"] = stream.getvalue()


def run(args, expected=None):
    p = sp.run(args, capture_output=True, encoding="utf8", errors="replace")
    if expected:
        if not p.returncode or expected not in p.stderr:
            raise RuntimeError((args, p.stderr[:2000]))
    elif p.returncode:
        raise RuntimeError((args, p.stderr[:2000]))
    return p.stdout


def compile_lib(name, opts):
    lib = build / ("lib" + name + ".rlib")
    cmd = ["rustc", "--edition=2021", *opts]
    run(
        cmd
        + ["--crate-type=rlib", "--crate-name=tinkertoy_rs", "src/lib.rs", "-o", lib]
    )
    return cmd + ["--extern", f"tinkertoy_rs={lib}"]


cpp = [
    os.getenv("CXX", "g++"),
    "-std=c++20",
    "-Itarget/ref/Scheduler/Sources",
    "-Itarget/ref/TinkerLibrary/TinkerLibrary",
]
rs = compile_lib("host", [])


def trace(cmd, ext):
    exe = build / (ext + (".exe" if os.name == "nt" else ""))
    run(cmd + [src / ("matrix." + ext), "-o", exe])
    return list(csv.reader(run([exe]).splitlines()))


a, b = trace(cpp, "cpp"), trace(rs, "rs")
assert len(a) == len(b) == 24
rows = []
for i, (left, right) in enumerate(zip(a, b)):
    assert left == right and left[0] == str(i), (i, left, right)
    assert (
        len(left[1]) == 12
        and sorted(left[1][-4:]) == list("0123")
        and len(left[2]) == 4
    )
    rows.append(
        [
            i,
            ["fifo", "priority"][i & 1],
            ["keep", "higher"][(i >> 1) & 1],
            ["keep", "balance"][(i >> 2) & 1],
            ["ignore", "rotate", "countdown"][i >> 3],
            *left[1:],
            *right[1:],
        ]
    )
record(
    "matrix",
    "id queue create wake tick cpp_trace cpp_budget rust_trace rust_budget",
    rows,
)
print("24 profiles match", flush=True)
cases = []
for n, (case, diagnostic) in enumerate(
    [("valid", None), ("missing", "missing_timer"), ("priority", "AnyPrioritizable")]
):
    run(cpp + ["-fsyntax-only", f"-DCASE={n}", src / "constraints.cpp"], diagnostic)
    cases.append(["cpp", case, diagnostic or "accepted"])
for case, diagnostic in [
    ("valid", None),
    ("missing", "Route<"),
    ("priority", "kernel::Priority"),
    ("incompatible", "Handler<"),
    ("duplicate", "E0119"),
    ("dimensions", "Schedule<"),
    ("capacity", "Fits<"),
    ("no_clock", "Handler<"),
    ("no_rank", "Rank<"),
]:
    run(
        rs
        + [
            "--emit=metadata",
            "--cfg",
            case,
            src / "constraints.rs",
            "-o",
            build / "check.rmeta",
        ],
        diagnostic,
    )
    cases.append(["rust", case, diagnostic or "accepted"])
record("constraints", "language input diagnostic", cases)
print("constraints verified", flush=True)
arm = compile_lib(
    "arm",
    [
        "--target",
        "thumbv7m-none-eabi",
        "-Cpanic=abort",
        "-Copt-level=s",
        "-Cembed-bitcode=yes",
    ],
)
cc = next(
    Path("target").glob("xpack-arm-*/bin/arm-none-eabi-g++.exe"), "arm-none-eabi-g++"
)
run(
    [
        cc,
        "-mcpu=cortex-m3",
        "-mthumb",
        "-std=gnu++20",
        "-D__KERNEL__",
        "-Itarget/ref/Execution/Sources",
        "-Itarget/ref/TinkerLibrary/TinkerLibrary",
        "-Itarget/ref/Architecture",
        "-c",
        src / "layout.cpp",
        "-o",
        build / "cpp.o",
    ]
)
run(arm + ["--emit=obj", "--crate-type=lib", src / "layout.rs", "-o", build / "rust.o"])


def sizes(name):
    with (build / name).open("rb") as f:
        return {
            s.name: s["st_size"]
            for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
        }


c, r = sizes("cpp.o"), sizes("rust.o")
rows = []
for key, expected in [
    ("stack_only", 4),
    ("with_id", 8),
    ("with_both", 12),
    ("task_state", 16),
    ("task_packed", 8),
]:
    assert c[key] == r[key] == expected
    rows.append([key, c[key], r[key]])
for key in ["raw", "assembled", "controller_min", "controller_full"]:
    rows.append([key, "", r[key]])
for key in [
    "fifo_all",
    "fifo_no_clock",
    "fifo_no_rank",
    "fifo_bare",
]:
    rows.append([key, "", r[key]])
assert r["fifo_all"] > r["fifo_no_clock"] > r["fifo_bare"]
assert r["fifo_all"] > r["fifo_no_rank"] > r["fifo_bare"]
assert r["raw"] == r["assembled"] and r["controller_full"] > r["controller_min"]
record("layout", "object cpp_bytes rust_bytes", rows)
print(rows, flush=True)
rows = []
for variant in ["raw", "minimal", "unused", "ignore_tick", "used", "shared"]:
    elf = build / (variant + ".elf")
    run(
        arm
        + [
            "--cfg",
            variant,
            "-Clto=fat",
            "-Ccodegen-units=1",
            "-Clink-arg=--entry=probe",
            src / "flash.rs",
            "-o",
            elf,
        ]
    )
    with elf.open("rb") as f:
        binary = ELFFile(f)
        assert binary.header["e_entry"] != 0
        text = binary.get_section_by_name(".text").data()
        rows.append([variant, len(text), hashlib.sha256(text).hexdigest()])
print(rows)
assert rows[0][1:] == rows[1][1:] == rows[2][1:] and rows[4][2] != rows[3][2]
record("flash", "variant text_bytes sha256_text", rows)
for name, content in files.items():
    path = out / name
    if "--write" in sys.argv:
        out.mkdir(exist_ok=True)
        path.write_text(content, encoding="utf8", newline="\n")
    expected = path.read_text(encoding="utf8")
    if name == "layout.csv" and Path("src/foundation/stacks.rs").exists():
        # R41: four suspension flags, four 16-byte records and three 32-bit words per controller.
        for profile, size in [("min", 208), ("full", 240)]:
            expected = expected.replace(f"controller_{profile},,{size}\n", f"controller_{profile},,{size+80}\n")
    if expected != content:
        raise ValueError(path)
