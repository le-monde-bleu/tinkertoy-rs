"""Replay R35 archival invariants. Run without -O at repository root."""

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

from run35 import ROOT as root, s

m = s.m
from compare23 import measure


reg = root / "regression"
old = root.parent / "r34"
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
        *Path("tools/r35").glob("*.*"),
        *Path("tools/r34").glob("*.*"),
        *Path("sdk").glob("*.py"),
        Path("sdk/contract_evidence.json"),
        *Path("tools/r31").glob("*.*"),
        *Path("tools/r32").glob("*.*"),
        *Path("tools/r33").glob("*.*"),
        *Path("tools/r33/stack").glob("*.*"),
        Path("tools/r33/stack/tests/stack.rs"),
        *Path("components/resource-guards").glob("*.*"),
        *Path("components/resource-guards/src").glob("*.rs"),
        Path("components/resource-guards/tests/migration.rs"),
        Path("src/tasks/controller.rs"),
        Path("src/scheduling/scheduler.rs"),
        Path("src/storage/memory.rs"),
        Path("tools/r32/tests/cases.rs"),
        *[
            Path(f)
            for f in (
                "src/services/interaction.rs",
                "src/contracts/identity.rs",
                "src/interfaces/ports.rs",
                "apps/sampler/src/lib.rs",
                "platforms/arm/board/interaction.rs",
                "platforms/ia32/app_sampler.rs",
                "platforms/shared/session.rs",
                "tools/paper/probes25.rs",
                "platforms/shared/edge.rs",
                "components/control/src/lib.rs",
            )
        ],
        Path("tests/resource30.rs"),
        Path("platforms/shared/lifecycle.rs"),
        *(
            Path("tools/route_a") / name
            for name in (
                "stage.py",
                "verify17.py",
                "regress15.py",
                "boundary.py",
                "owners.py",
            )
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
    print("R35 snapshot PASS", len(files))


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
            if "oracle_smoke ... ok" not in text:
                # --nocapture includes the six measured histories between
                # the test name and its terminal status.
                block = text.split("oracle_smoke ... mode,queue", 1)[1].split(
                    "test reentrant", 1
                )[0]
                assert block.strip().endswith("ok")
                for mode in ("tagged", "single", "drain"):
                    for q in ("ring", "shift"):
                        assert re.search(
                            rf"^{mode},{q},3,729,2187,\d+,\d+,\d+,729,0$", block, re.M
                        )
    for f in ("ablation.csv", "probes.csv", "assembly.csv", "behavior.csv"):
        before = (old / f).read_text()
        assert (root / f).read_text() == before, f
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
    from sampler35 import run

    for mode in ["bitmap", "refuse", "corrupt", "tail"]:
        for arch in ("arm", "ia32"):
            run(mode, arch, False)
    for suite in ["host", "miri"]:
        text = (root / "cases" / (suite + ".txt")).read_text()
        assert "8 passed; 0 failed; 0 ignored" in text
        assert all(f"test case_e{i} ... ok" in text for i in range(1, 9))
    rules = rows(Path("tools/r32/rules.csv"))
    assert [r["id"] for r in rules] == [f"case-E{i}" for i in range(1, 9)]
    assert all(all(r.values()) for r in rules)
    table(
        "cases.csv",
        "version id host miri policy",
        [["1", r["id"], "pass", "pass", r["policy"]] for r in rules],
    )
    full = rows(root / "control.csv")
    counts = dict(fifo=6561, pool=16384, protocol=117649, exhaustion=65535, handoff=378)
    assert len(full) == 80
    for case in "QTEP":
        for providers in ["00", "10", "01", "11"]:
            checks = [
                r for r in full if r["case"] == case and r["providers"] == providers
            ]
            assert {r["unit"]: int(r["checks"]) for r in checks} == counts
            for r in checks:
                affected = providers[1] == "1" and r["unit"] in ("handoff", "pool")
                affected |= providers[0] == "1" and r["unit"] != "pool"
                assert int(r["revalidate"]) == affected
    before = rows(old / "regression/probe.csv")
    probes = rows(reg / "probe.csv")
    assert len(before) == len(probes) == 4
    metrics = []
    for a, b in zip(before, probes, strict=True):
        assert (a["schedule"], a["implementation"]) == (
            b["schedule"],
            b["implementation"],
        )
        for name in ("flash_B", "object_B", "static_B"):
            metrics.append(
                [
                    a["schedule"],
                    a["implementation"],
                    name,
                    a[name],
                    b[name],
                    int(b[name]) - int(a[name]),
                ]
            )
    table("event_delta.csv", "schedule implementation metric r34 r35 delta", metrics)
    baseline = rows(old / "regression/platforms/matrix.csv")
    after = rows(reg / "platforms/matrix.csv")
    diff = []
    for a in baseline:
        (b,) = [b for b in after if (a["case"], a["arch"]) == (b["case"], b["arch"])]
        assert a["frames"] == b["frames"]
        for f in ("file_B", "static_or_loaded_B", "msp", "task_max"):
            if a[f]:
                diff.append(
                    [a["case"], a["arch"], f, a[f], b[f], int(b[f]) - int(a[f])]
                )
    table("platform_delta.csv", "case arch metric r34 r35 delta", diff)
    print("R35 cases and paired platform data PASS")


def migration():
    from replay import matrix34, policy34, ablate34
    import frames35

    sys.path.insert(0, "tools/r33")
    import evidence33

    evidence33.root = root

    evidence33.run(False, False)
    evidence33.compile_fail(False)
    policy34.audit(False)
    policy34.provenance(False)
    policy34.dependency_matrix(False)
    ablate34.run(False)
    for arch in ("arm", "ia32"):
        matrix34.history(arch, False)
        matrix34.compare(arch, False)
    frames35.check(False)
    sys.path.insert(0, "tools/r31")
    import model31 as graph
    from copy import deepcopy

    frozen = deepcopy(graph.DEPS)
    ops = rows(Path("tools/r33/contracts.csv"))
    assert len(ops) == 9 and all(
        list(row) == list(graph.rows[0]) and all(row.values()) for row in ops
    )
    base = graph.BASE.copy()
    nodes = graph.NODES.copy()
    try:
        graph.BASE.update(
            dict(
                ready_store="Lazy",
                policy="RoundRobin",
                book="FreeList",
                controller="Tasks",
                port="trap",
            )
        )
        for op in ops:
            assert op["id"] not in graph.NODES
            graph.NODES[op["id"]] = op["depends"].split()
        deps = {r["id"]: sorted(graph.dependencies(r["id"])) for r in ops}
        assert set(deps["rotate"]) == {"policy", "ready_store"}
        assert set(deps["reclaim"]) == set(graph.BASE) - set(base)
        assert {
            k: sorted(graph.dependencies(v)) for k, v in graph.UNITS.items()
        } == frozen
        table(
            "dependencies.csv",
            "operation providers",
            [[k, "+".join(v)] for k, v in deps.items()],
        )
    finally:
        graph.BASE = base
        graph.NODES = nodes
    results = []
    classes = []

    def classify(label, subset, col):
        legal = [r[col] in ("1", "True") for r in subset]
        ok = [r["accepted"] in ("1", "True") for r in subset]
        denied = sum(a and not b for a, b in zip(legal, ok))
        passed = sum(b and not a for a, b in zip(legal, ok))
        assert len(ok) > 0 and denied == 0 and passed == (4 if label == "F3" else 0)
        classes.append([label, len(ok), sum(legal), sum(ok), denied, passed])

    for tag in ("E", "F3"):
        classify(
            tag, [r for r in rows(root / "assembly.csv") if r["case"] == tag], "legal"
        )
    for mode in matrix34.MODES:
        classify(
            "selection-" + mode,
            [r for r in rows(root / "selection.csv") if r["mode"] == mode],
            "expected",
        )
    for arch in ("arm", "ia32"):
        for mode in matrix34.MODES:
            classify(
                arch + "-" + mode,
                [
                    r
                    for r in rows(root / "history" / arch / "matrix.csv")
                    if r["mode"] == mode
                ],
                "legal",
            )
        matrix = rows(root / "comparison" / arch / "matrix.csv")
        assert len(matrix) == 27
        for a in matrix:
            if a["mode"] != "full":
                continue
            b, c = [r for r in matrix if r["case"] == a["case"] and r["mode"] != "full"]
            assert b["mode"] == "auto" and c["mode"] == "manual"
            for k in ("file", "static_or_loaded", "msp", "task"):
                if a[k]:
                    results.append(
                        [
                            a["case"],
                            arch,
                            k,
                            a[k],
                            b[k],
                            c[k],
                            int(a[k]) - int(b[k]),
                            int(b["sha256"] == c["sha256"]),
                        ]
                    )
    table(
        "pruning.csv",
        "case arch metric full auto manual saved same_auto_manual_elf",
        results,
    )
    table(
        "classification.csv",
        "set inputs legal accepted false_reject false_accept",
        classes,
    )
    assert all(int(r["delta"]) == 0 for r in rows(root / "platform_delta.csv"))
    print("R35 ready and stack migration PASS")


if __name__ == "__main__":
    assert __debug__ and set(sys.argv[1:]) <= {"--record", "--partial"}
    validate()
    migration()
    strong()
    evidence()
    from report35 import check

    check(table, measure)
    from recover35 import experiment

    experiment(False)
    if "--partial" not in sys.argv:
        groups = list(reg.glob("*-run.csv"))
        codes = [r["exit"] for g in groups for r in rows(g)]
        assert len(groups) == 18 and codes == ["0"] * 59, (len(groups), len(codes))
        assert (
            reg / "baseline.txt"
        ).read_text().strip() == "4d0539374e98483d898c76b872558e8a24eed9ba"
        print("18 groups, 59 commands PASS")
        snapshot()
    print("R35 strong controls, counterexamples and Miri evidence PASS")
