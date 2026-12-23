"""Replay R31 archival invariants. Run without -O at repository root."""

import csv
import hashlib
import io
import json
import re
import statistics
import shutil
import tempfile
import gzip
import sys
from pathlib import Path

from run31 import ROOT as root, s

m = s.m
from compare23 import measure


reg = root / "regression"
old = root.parent / "r30"
record = "--record" in sys.argv


def rows(path):
    return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))


def data(path):
    return json.loads(path.read_bytes())


def table(name, fields, items):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(fields.split())
    w.writerows(items)
    file = root / name
    if record:
        file.write_text(buf.getvalue(), newline="\n")
    assert file.read_text() == buf.getvalue(), file


def strong():
    fixed = None
    result = []
    for arch in ("arm", "ia32"):
        for case in "QTEP":
            src = root / "strong" / arch / case
            image = src / "monitor.elf"
            assert (src / "system.toml").read_text() == Path(
                "apps/edge/system.toml"
            ).read_text()
            values = measure(image, arch)
            times = []
            stacks = []
            for i in range(3):
                for mode in ("time", "trace"):
                    folder = src / f"{mode}{i}"
                    log = data(folder / "uart.json")
                    tx = [r["tx"] for r in log]
                    if fixed is None:
                        fixed = tx
                    assert len(log) == 116 and tx == fixed
                    m.e.drive(
                        None,
                        m.e.stack(image, arch),
                        1024 if arch == "arm" else 4096,
                        True,
                        True,
                        log,
                    )
                    if mode == "time":
                        times.extend(r["us"] for r in log)
                    elif arch == "arm":
                        with tempfile.TemporaryDirectory() as d:
                            local = Path(d) / image.name
                            shutil.copyfile(image, local)
                            shutil.copyfile(
                                folder / "monitor.ram", local.with_suffix(".ram")
                            )
                            metric = measure(local, arch)
                            assert metric[:2] == values[:2]
                            stacks.append(metric[2:])
                        m.segments(gzip.decompress((folder / "edges.gz").read_bytes()))
            if stacks:
                assert len(stacks) == 3 and stacks[0] == values[2:]
                values[2:] = map(max, zip(*stacks))
            result.append(
                [
                    arch,
                    case,
                    *values,
                    6,
                    len(times),
                    statistics.median(times),
                    sorted(times)[330],
                    hashlib.sha256(image.read_bytes()).hexdigest(),
                ]
            )
    table(
        "resources.csv",
        "arch case file static_or_loaded msp task boots samples median_us p95_us sha256",
        result,
    )


def snapshot():
    # Treat text as LF for Windows checkouts, preserve all binary artifacts.
    manifest = root / "sha256.json"
    sources = [
        *Path("tools/r31").glob("*.*"),
        Path("docs/paper/R31-PROTOCOL.md"),
        Path("tests/resource30.rs"),
        Path("platforms/shared/lifecycle.rs"),
        *(
            Path("tools/route_a") / name
            for name in ("stage.py", "verify17.py", "regress15.py")
        ),
        *Path("tools/r30").glob("*.py"),
        *Path("tools/r30").glob("*.rs"),
    ]
    files = {}
    for path in [*sources, *root.rglob("*")]:
        if path == manifest or not path.is_file() or "__pycache__" in path.parts:
            continue
        buf = path.read_bytes()
        if path.suffix in {
            ".csv",
            ".json",
            ".txt",
            ".toml",
            ".rs",
            ".py",
            ".md",
            ".ld",
            ".mjs",
            ".asm",
            ".cpp",
            ".lock",
        }:
            buf = buf.replace(b"\r\n", b"\n")
        files[path.as_posix()] = hashlib.sha256(buf).hexdigest()
    if record:
        manifest.write_text(
            json.dumps(files, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    expected = data(manifest)
    assert expected == files, [
        p for p in expected.keys() | files.keys() if expected.get(p) != files.get(p)
    ][:5]
    print("R31 snapshot PASS", len(files))


def evidence():
    for flag in ("all-features", "no-default-features"):
        lines = (root / (flag + ".txt")).read_text().splitlines()
        assert lines and all(
            "test result: ok." in line and "0 failed" in line for line in lines
        )
    assert "3 passed" in (root / "sessions.txt").read_text()
    assert len(rows(reg / "platforms/matrix.csv")) == 20
    assert len(rows(reg / "uart/matrix.csv")) == 24
    assert all(r["exit"] == "0" for r in rows(reg / "check-run.csv"))
    for name, count in [("suites", 19), ("P", 2), ("Q", 2), ("T", 2), ("E", 2)]:
        text = (root / "miri" / (name + ".txt")).read_text()
        assert (
            sum(
                map(
                    int,
                    re.findall(
                        r"ok\. (\d+) passed; 0 failed; 0 ignored; .*?; 0 filtered out;",
                        text,
                    ),
                )
            )
            == count
        )
        if name == "suites":
            assert "oracle_smoke ... ok" in text
    for f in ("ablation.csv", "probes.csv", "assembly.csv", "behavior.csv"):
        assert (root / f).read_text() == (old / f).read_text(), f
    matrix = rows(root / "switch/matrix.csv")
    assert len(matrix) == 20
    assert {
        (r["arch"], r["scheduler"], r["queue"], r["pool"])
        for r in matrix
        if r["frames"] == "116"
    } == {
        (a, s, q, p)
        for a in ("arm", "ia32")
        for s in ("cooperative", "preempt")
        for q in ("Ring", "Shift")
        for p in ("slots", "bitmap")
    }
    for arch in ("arm", "ia32"):
        for fault, at in [("refuse", 6), ("corrupt", 7)]:
            a = data(root / "switch/r24" / arch / fault / "uart.json")
            b = data(root / "switch" / arch / ("preempt-Ring-" + fault) / "uart.json")
            assert a[: at - 1] == b[: at - 1] and a[at - 1][0] == b[at - 1][0]
            assert a[at - 1][1] != b[at - 1][1] and b[at - 1][1].startswith("ff")
            if fault == "refuse":
                assert b[6][1].startswith("2901004e") and b[7][1] == "2e010000"
            else:
                assert a[6][1] == "2e010000" and b[7][1] == "ff010008"


def validate():
    from model31 import ALL, MANUAL, DEPS, inputs, select

    assert data(root / "dependencies.json") == DEPS
    assert (
        select({}, inputs("P", "00"))
        == select(dict(inputs("P", "10"), queue="other"), inputs("P", "00"))
        == ALL
    )
    assert (
        hashlib.sha256(
            Path("docs/paper/R31-PROTOCOL.md").read_text(encoding="utf8").encode()
        ).hexdigest()
        == (root / "protocol.sha256").read_text().strip()
    )
    records = rows(root / "revalidation.csv")
    assert len(records) == 220
    faults = rows(root / "faults.csv")
    assert len(faults) == 160
    costs = []
    for c in "QTEP":
        for k in ["00", *MANUAL]:
            u = select(inputs(c, "00"), inputs(c, k))
            assert u == MANUAL.get(k, [])
            for mode in ("value", "overwrite"):
                group = [
                    r
                    for r in faults
                    if (r["case"], r["change"], r["pool_fault"]) == (c, k, mode)
                ]
                assert [r["unit"] for r in group] == ALL
                for r in group:
                    assert int(r["model"]) == int(r["manual"]) == (r["unit"] in u)
                    assert int(r["failed"]) <= int(r["model"])
                fails = {r["unit"] for r in group if int(r["failed"])}
                assert ("fifo" in fails) == (k[0] == "1") and ("pool" in fails) == (
                    k[1] == "1"
                )
            for m in ["full", "manual", "model"] if k != "00" else ["baseline"]:
                units = ALL if m in ("full", "baseline") else u
                n = sum(
                    dict(
                        fifo=6561,
                        pool=16384,
                        protocol=117649,
                        exhaustion=65535,
                        handoff=378,
                    )[a]
                    for a in units
                )
                g = [
                    r
                    for r in records
                    if (r["case"], r["change"], r["method"]) == (c, k, m)
                ]
                assert [int(r["round"]) for r in g] == list(
                    range(1 if k == "00" else 6)
                )
                assert all(
                    int(r["histories"]) == n and r["units"] == "+".join(units)
                    for r in g
                )
                if k != "00":
                    costs.append(
                        [
                            c,
                            k,
                            m,
                            n,
                            *[
                                statistics.median(int(r[field]) for r in g[1:])
                                for field in ("validation_ns", "selection_ns")
                            ],
                        ]
                    )
    table("cost.csv", "case change method histories median_ns median_select_ns", costs)
    w = rows(root / "witness.csv")
    assert len(w) == 12 and [int(w[i]["first"]) for i in (0, 5, 10)] == [7, 3, 7]
    print("R31 model, controls, evidence selection PASS")


if __name__ == "__main__":
    assert __debug__ and set(sys.argv[1:]) <= {"--record", "--partial"}
    validate()
    strong()
    evidence()
    if "--partial" not in sys.argv:
        groups = list(reg.glob("*-run.csv"))
        codes = [r["exit"] for g in groups for r in rows(g)]
        assert len(groups) == 18 and codes == ["0"] * 59, (len(groups), len(codes))
        assert (
            reg / "baseline.txt"
        ).read_text().strip() == "1eab50b6b0d0160360d86e06da9e93b39877c8d2"
        print("18 groups, 59 commands PASS")
        snapshot()
    print("R31 strong controls, counterexamples and Miri evidence PASS")
