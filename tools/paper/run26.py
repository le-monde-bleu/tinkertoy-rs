import sys, json, subprocess as sp
from pathlib import Path
import run23, run24, clients24, edge24, matrix25, control25, probes25, size25
from compare23 import read

ROOT = Path("results/paper/r26")
PREV = ROOT.parent / "r25"
REG = ROOT / "regression"


def extensions(check):
    edge24.OUT = ROOT / "edge"
    matrix25.OUT = control25.OUT = ROOT / "switch"
    size25.OUT = ROOT / "size"
    edge24.CHECK = matrix25.CHECK = control25.CHECK = size25.CHECK = check
    edge24.main()
    matrix25.matrix()
    control25.main()
    size25.main()


import io, csv, hashlib
from compare23 import measure
from build26 import SRC, queued, OUT, ARM, ZIG
import measure26


def compare(record):
    run24.ROOT, run24.PREV, run24.REG = ROOT, PREV, REG
    run24.RECORD = record
    run24.compare()
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(
        ["arch", "clients", "scheduler"]
        + [
            k + "_" + v
            for k in ("file", "static_or_loaded", "msp", "task")
            for v in ("r25", "r26", "delta")
        ]
    )
    for arch in edge24.ARCHES:
        for clients in (1, 2):
            for mode in ("cooperative", "preempt"):
                path = Path("edge", arch, f"{clients}-{mode}")
                a, b = PREV / path, ROOT / path
                assert (a / "system.toml").read_text() == (
                    b / "system.toml"
                ).read_text()
                row = [arch, clients, mode]
                for old, new in zip(
                    measure(a / "monitor.elf", arch),
                    measure(b / "monitor.elf", arch),
                    strict=True,
                ):
                    row.extend([old, new, new - old if old != "" else ""])
                w.writerow(row)
    run24.archive(ROOT / "edge-delta.csv", s.getvalue())


def layout_audit():
    import re

    rows = [
        [
            "case",
            "file",
            "text",
            "rodata",
            "function_bytes",
            "alloc_error_address",
            "framework_path_count",
        ]
    ]
    for name in ("buddy_heap", "retain", "edge"):
        if name == "edge":
            paths = [
                ROOT / "edge/ia32/2-preempt/monitor.elf",
                OUT / "ia32/E/monitor.elf",
            ]
        else:
            paths = [
                r / "regression/model" / name / "arm/lifecycle.elf"
                for r in (PREV, ROOT)
            ]
        for p in paths:
            with p.open("rb") as f:
                elf = measure26.ELFFile(f)
                symbols = elf.get_section_by_name(".symtab")
                ro = elf.get_section_by_name(".rodata")
                funcs = {
                    (s["st_value"], s["st_size"])
                    for s in symbols.iter_symbols()
                    if s["st_info"]["type"] == "STT_FUNC"
                }
                address = next(
                    (
                        s["st_value"] & ~1
                        for s in symbols.iter_symbols()
                        if s.name == "__rust_alloc_error_handler"
                    ),
                    "",
                )
                names = re.findall(rb"[ -~]+\.rs", p.read_bytes())
                rows.append(
                    [
                        name,
                        p.as_posix(),
                        elf.get_section_by_name(".text").data_size,
                        ro.data_size if ro else 0,
                        sum(n for _, n in funcs),
                        address,
                        sum(b"tmp" in s for s in names),
                    ]
                )
    t = io.StringIO()
    csv.writer(t, lineterminator="\n").writerows(rows)
    run24.archive(ROOT / "layout.csv", t.getvalue())


def review(record):
    layout_audit()
    measure26.summary(record)
    if record:
        versions = {
            k: sp.check_output(args, text=True).splitlines()[0]
            for k, args in {
                "arm": [ARM / "arm-none-eabi-g++.exe", "--version"],
                "ia32": [ZIG, "clang", "--version"],
                "host": ["g++", "--version"],
                "rust": ["rustc", "--version"],
            }.items()
        }
        run24.archive(ROOT / "compilers.json", json.dumps(versions, indent=2) + "\n")
    assert set(json.loads((ROOT / "compilers.json").read_bytes())) == {
        "arm",
        "ia32",
        "host",
        "rust",
    }
    behavior = read(ROOT / "behavior.csv")
    assert [r["case"] for r in behavior] == [
        "B",
        "C",
        "D",
        "Q",
        "E",
        "Q-Shift",
        "E-Shift",
    ]
    assert len({r["digest"] for r in behavior}) == 1
    assert all(r["words"] == "117649" and r["exhaustion"] == "65535" for r in behavior)
    a = read(ROOT / "assembly.csv")
    ref = read(REG / "uart/matrix.csv")
    assert len(a) == 48 and len(ref) == 24
    key = lambda r: tuple(r[k] for k in ["queue", "protocol", "shared", "buffers"])
    compiler = {key(r): r["decision"] == "allow" for r in ref}
    assert len(compiler) == 24 and sum(compiler.values()) == 20
    assert all("E0080" in r["reason"] for r in ref if not compiler[key(r)])
    assert all(
        compiler[key(r)] == (r["legal"] == "True")
        and (r["accepted"] == "True") == (compiler[key(r)] or r["case"] == "F3")
        for r in a
    )
    assert (ROOT / "ablation.csv").read_text().splitlines()[1:] == [
        "E,false,None,false,true",
        "F1,true,Some([11]),false,true",
        "F2,false,None,true,false",
    ]
    boots = json.loads((ROOT / "historical/boots.json").read_bytes())
    assert len(boots) == 12 and len({tuple(r[:3]) for r in boots}) == 12
    assert all(r[-1] == "pass" for r in boots if r[1] == "cpp-uart-idle")
    rows = [["case", "category", "path", "physical", "nonblank_noncomment"]]
    for case, kind, path in [
        ("B", "service", SRC / "b.cpp"),
        ("B", "ffi", SRC / "b.rs"),
        ("C", "service", SRC / "c.rs"),
        ("D", "service", SRC / "d.rs"),
        ("Q", "generated-service", SRC / "d.rs"),
        ("E", "service", Path("components/control/src/lib.rs")),
        *[
            ("E", "shared", Path("src/contracts") / p)
            for p in ["transfer.rs", "tickets.rs", "request.rs"]
        ],
        *[("all", "test", SRC / p) for p in ["test.rs", "f.rs"]],
        *[("all", "tool", p) for p in sorted(SRC.parent.glob("*26.py"))],
    ]:
        code = path.read_text(encoding="utf8")
        if case == "Q":
            code = queued(code)
            run24.archive(ROOT / "queued.rs", code)
        lines = code.splitlines()
        rows.append(
            [
                case,
                kind,
                path.as_posix(),
                len(lines),
                sum(
                    bool(x.strip()) and not x.strip().startswith(("//", "# "))
                    for x in lines
                ),
            ]
        )
    assert sum(1 for r in read(OUT / "resources.csv") if r["arch"] == "arm") == 15
    t = io.StringIO()
    csv.writer(t, lineterminator="\n").writerows(rows)
    run24.archive(ROOT / "cost.csv", t.getvalue())


def features():
    for flag in ("--all-features", "--no-default-features"):
        log = sp.check_output(
            ["cargo", "test", "--quiet", "--locked", "--offline", flag],
            stderr=sp.STDOUT,
        )
        (ROOT / (flag[2:] + ".txt")).write_text(
            "\n".join(
                x
                for x in log.decode(errors="replace").splitlines()
                if x.startswith("test result:")
            )
            + "\n",
            newline="\n",
        )


def main():
    assert __debug__
    if "--features" in sys.argv:
        return features()
    if "--clients" in sys.argv:
        clients24.ROOT = probes25.ROOT = ROOT
        clients24.OUT = ROOT / "downstream"
        clients24.main()
        probes25.main()
        return
    if "--extensions" in sys.argv:
        return extensions(False)
    assert sys.argv[1:] in ([], ["--record"])
    record = len(sys.argv) > 1
    files = list(REG.glob("*-run.csv"))
    assert (
        len(files) == 18 and [r["exit"] for f in files for r in read(f)] == ["0"] * 59
    )
    assert (
        REG / "baseline.txt"
    ).read_text().strip() == "e84dabaf85844590557836a9d4ded6a49cf4bb7a"
    assert "3 passed" in (ROOT / "sessions.txt").read_text()
    assert json.loads((ROOT / "downstream/isolation.json").read_bytes()) == json.loads(
        (PREV / "downstream/isolation.json").read_bytes()
    )
    for label in ("all-features", "no-default-features"):
        tests = (ROOT / (label + ".txt")).read_text().splitlines()
        assert tests and all("test result: ok." in x and "0 failed" in x for x in tests)
    extensions(True)
    assert len(read(ROOT / "probes.csv")) == 12
    compare(record)
    review(record)
    run23.ROOT = ROOT
    run23.DIGEST = ROOT / "sha256.json"
    data = run23.manifest()
    cpp = SRC / "b.cpp"
    data[cpp.as_posix()] = hashlib.sha256(
        cpp.read_bytes().replace(b"\r\n", b"\n")
    ).hexdigest()
    run24.archive(run23.DIGEST, json.dumps(data, sort_keys=True, indent=2) + "\n")
    print("R26 PASS", len(data))


if __name__ == "__main__":
    main()
