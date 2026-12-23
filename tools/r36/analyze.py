"""Recompute acceptance tables from R35 addresses in the isolated copy and R36 probes."""

import csv, json, sys, gzip, statistics, math, hashlib, struct, itertools, collections, io
from pathlib import Path
from rebuild import OUT, ROOT, OLD, PIN, git, dump
from probe import table, queues
from ops import services

sys.path.insert(0, "tools/r35")
from run35 import s
from compare23 import measure

m = s.m
A = OUT / "rebuild"
B = ROOT / OLD
D = OUT / "probes"
RECORD = "--record" in sys.argv


def data(f):
    return json.loads(f.read_bytes())


def rows(f):
    return list(csv.DictReader(f.read_text(encoding="utf8").splitlines()))


def write(name, header, items):
    table(OUT / (name + ".csv"), header, items, RECORD)


def stats(v):
    return [
        len(v),
        statistics.median(v),
        sorted(v)[math.ceil(0.95 * len(v)) - 1],
        max(v),
    ]


def pct(a, b):
    return round((a - b) * 100 / b, 3) if b else ""


def digest(f):
    buf = f.read_bytes()
    if f.suffix in {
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
        ".svg",
    }:
        buf = buf.replace(b"\r\n", b"\n")
    return hashlib.sha256(buf).hexdigest()


def archive():
    assert data(OUT / "environment.json")["commit"] == PIN
    assert data(OUT / "inputs.json") == data(ROOT / "results/paper/r27/inputs.json")
    assert all(x[-1] == 0 for x in data(OUT / "commands.json"))
    for base in (A, B):
        files = data(base / "sha256.json")
        for p, expected in files.items():
            f = Path(p)
            file = base / f.relative_to(OLD) if f.is_relative_to(OLD) else ROOT / f
            assert digest(file) == expected, (base, p)
        assert {
            p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()
        } == {"sha256.json"} | {
            Path(p).relative_to(OLD).as_posix()
            for p in files
            if Path(p).is_relative_to(OLD)
        }
    assert len(rows(A / "regression/check-run.csv")) > 0
    commands = [r for f in (A / "regression").glob("*-run.csv") for r in rows(f)]
    assert len(commands) == 59 and all(r["exit"] == "0" for r in commands)
    for n in ["faults", "witness"]:
        assert rows(D / (n + ".csv")) == rows(ROOT / "results/paper/r31" / (n + ".csv"))
    queues(D, False)
    services(A, D, False)


def paired():
    matches = []
    for file, fields in [
        (
            "regression/platforms/matrix.csv",
            "case arch frames file_B static_or_loaded_B msp task_max",
        ),
        ("resources.csv", "case arch file static_or_loaded msp task"),
        (
            "comparison/arm/matrix.csv",
            "case mode guards file static_or_loaded msp task",
        ),
        (
            "comparison/ia32/matrix.csv",
            "case mode guards file static_or_loaded msp task",
        ),
        (
            "history/arm/matrix.csv",
            "index mode legal accepted file static_or_loaded msp task",
        ),
        (
            "history/ia32/matrix.csv",
            "index mode legal accepted file static_or_loaded msp task",
        ),
    ]:
        old, new = rows(B / file), rows(A / file)
        for i, (x, y) in enumerate(zip(old, new, strict=True)):
            for k in fields.split():
                if x[k] != y[k]:
                    assert (
                        file.startswith("regression/")
                        and x["case"] == "gateway"
                        and x["arch"] == "ia32"
                        and k in ("file_B", "static_or_loaded_B")
                        and int(y[k]) - int(x[k]) == 4
                    ), (file, i, k, x[k], y[k])
                    from verify_clean import alignment

                    assert alignment(B, A) == data(D / "strict.json")["verified"]
        linked = [
            (x, y)
            for x, y in zip(old, new)
            if x["sha256"] and x.get("link", "linked") == "linked"
        ]
        matches.append(
            [
                file,
                len(linked),
                sum(x["sha256"] == y["sha256"] for x, y in linked),
                sum(all(x[k] == y[k] for k in fields.split()) for x, y in linked),
            ]
        )
    write("repeatability", "input images equal_sha256 equal_resources", matches)
    for n in (
        "control",
        "faults",
        "invalidation",
        "assembly",
        "classification",
        "recovery",
        "migration_impact",
        "pruning",
        "dependencies",
        "diagnostics",
        "selection",
        "rule_ablation",
        "provider",
        "compile",
        "unit_runs",
    ):
        assert rows(A / (n + ".csv")) == rows(B / (n + ".csv")), n


def primary():
    times = []
    scores = []
    diffs = []
    raw = []
    reference = rows(ROOT / "results/paper/r28/paired.csv")
    for arch in ("arm", "ia32"):
        values = {}
        for c in "QTEP":
            folder = A / "strong" / arch / c
            image = folder / "monitor.elf"
            vals = list(measure(image, arch))
            mem = ["", ""]
            if arch == "arm":
                _, _, k, t = m.layout(image)
                mem = [k[1] - k[0], sum(end - start for start, end in t)]
            runs = collections.defaultdict(list)
            for i in range(3):
                for mode in ("time", "trace"):
                    f = folder / (mode + str(i))
                    items = data(f / "uart.json")
                    assert len(items) == 116
                    alarms = m.e.drive(
                        None,
                        m.e.stack(image, arch),
                        1024 if arch == "arm" else 4096,
                        True,
                        True,
                        items,
                    )
                    if mode == "time":
                        costs = [r["us"] for r in items]
                        runs["frame_us"] += costs
                        runs["loop_us"].append(sum(costs))
                        runs["alarm_us"] += alarms
                        # Per-ID service cost, including retries for that ID, not queue residence.
                        groups = collections.defaultdict(int)
                        for r in items:
                            op, key, val = struct.unpack("<BHB", bytes.fromhex(r["tx"]))
                            groups[key] += r["us"]
                        assert set(groups) == set(range(10))
                        runs["id_us"] += [groups[x] for x in range(1, 10)]
                        runs["cancelled_id_us"].append(groups[7])
                    elif arch == "arm":
                        total, irq = m.segments(
                            gzip.decompress((f / "edges.gz").read_bytes())
                        )
                        runs["trace_instructions"].append(total)
                        for key, v in irq.items():
                            runs["irq" + str(key) + "_instructions"] += v
                        import tempfile, shutil

                        with tempfile.TemporaryDirectory() as td:
                            local = Path(td) / image.name
                            shutil.copyfile(image, local)
                            shutil.copyfile(
                                f / "monitor.ram", local.with_suffix(".ram")
                            )
                            measured = list(measure(local, arch))
                            assert measured[:2] == vals[:2]
                            vals[2:] = map(max, zip(vals[2:], measured[2:]))
            (rec,) = [
                r
                for r in rows(A / "resources.csv")
                if r["arch"] == arch and r["case"] == c
            ]
            assert list(map(str, vals)) == [
                rec[k] for k in ("file", "static_or_loaded", "msp", "task")
            ]
            assert stats(runs["frame_us"])[1:3] == [
                float(rec["median_us"]),
                int(rec["p95_us"]),
            ]
            for what, v in runs.items():
                times.append([arch, c, what, *stats(v)])
            values[c] = dict(zip(("file", "static_or_loaded", "msp", "task"), vals))
            raw.append([arch, c, *vals, *mem])
        for c in "QTEP":
            for base in "QTE":
                for field, x in values[c].items():
                    if x == "":
                        continue
                    y = values[base][field]
                    if base in "QE":
                        (prev,) = [
                            v
                            for v in reference
                            if (v["case"], v["arch"], v["metric"])
                            == (base, arch, field)
                        ]
                        if arch == "arm":
                            assert int(prev["r28"]) == y
                    diffs.append([arch, c, base, field, x, y, x - y, pct(x, y)])
            if arch == "arm":
                for field, budget in [
                    ("file", 10),
                    ("static_or_loaded", 0),
                    ("task", 20),
                ]:
                    x, y = values[c][field], values["Q"][field]
                    scores.append(
                        [
                            c,
                            field,
                            x,
                            y,
                            pct(x, y),
                            budget,
                            int(100 * (x - y) <= budget * y),
                        ]
                    )
    write("time", "arch case metric samples median p95 maximum", times)
    write(
        "resources",
        "arch case file static_or_loaded msp task reserved_msp reserved_tasks",
        raw,
    )
    write("delta", "arch case base metric value baseline delta delta_pct", diffs)
    write("budget", "case metric value Q delta_pct limit_pct pass", scores)


def operations():
    metrics = []
    for f, keys in [
        ("queue", "queue guard operation"),
        ("services", "arch system mode op"),
    ]:
        groups = collections.defaultdict(list)
        for row in rows(D / (f + ".csv")):
            groups[tuple(row[k] for k in keys.split())].append(int(row["instructions"]))
        for k, v in sorted(groups.items()):
            if f == "queue":
                arch = "arm"
                target, mode, op = k
                baseline = groups[target, "0", op]
            else:
                arch, target, mode, op = k
                baseline = groups[arch, target, "auto", op]
            delta = statistics.median(v) - statistics.median(baseline)
            metrics.append(
                [
                    arch,
                    target,
                    mode,
                    op,
                    *stats(v),
                    delta,
                    pct(statistics.median(v), statistics.median(baseline)),
                ]
            )
    write(
        "operations",
        "arch system mode op samples median p95 maximum delta delta_pct",
        metrics,
    )
    for name in [
        "default",
        "linked",
        "buddy",
        "kill",
        "new",
        "no-proof",
        "no-ready",
        "no-book",
        "edge",
    ]:
        for arch in ("arm", "ia32"):
            full, auto, manual = [
                r
                for r in rows(A / "comparison" / arch / "matrix.csv")
                if r["case"] == name
            ]
            assert auto["sha256"] == manual["sha256"]
            assert (auto["guards"] == "both") == (name in {"new", "no-proof"})


def path_cost():
    from elftools.elf.elffile import ELFFile

    result = []
    for c in "QE":
        records = []
        for tag, p in [
            ("R28", ROOT / "results/paper/r28/matched/ia32" / c),
            ("clean", A / "strong/ia32" / c),
            ("short", D / "short/ia32" / c),
        ]:
            path = p / "monitor.elf"
            if tag == "R28":
                assert (
                    digest(path)
                    == data(ROOT / "results/paper/r28/sha256.json")[
                        path.relative_to(ROOT).as_posix()
                    ]
                )
            with path.open("rb") as stream:
                elf = ELFFile(stream)
                seg = [
                    elf.get_section_by_name(n)["sh_size"]
                    for n in (".text", ".rodata", ".data", ".bss")
                ]
            v = [*measure(path, "ia32")[:2], *seg]
            records.append(v)
            result.append([c, tag, *v, digest(path)])
        old, now, short = records
        assert short == old and now[2] == old[2] and now[4:] == old[4:]
        assert now[0] - old[0] == now[3] - old[3]
    write("paths", "case version file loaded text rodata data bss sha256", result)


def scope():
    files = []
    for line in git(
        ROOT,
        "diff",
        "--no-renames",
        "--numstat",
        "f6d781f",
        PIN,
        "--",
        "src",
        "apps",
        "components",
        "platforms",
        "sdk",
        "tests",
        "tools",
    ).splitlines():
        add, delete, path = line.split("\t")
        if path.endswith("Cargo.lock"):
            continue
        if path in (
            "tools/r35/tail.rs",
            "tools/r31/prototype.rs",
            "tools/r30/typed.rs",
        ):
            group = "providers"
        elif (
            path.endswith(".csv")
            and "tools/r" in path
            or path == "sdk/contract_evidence.json"
        ):
            group = "metadata"
        elif path.startswith("components/resource-guards/src/"):
            group = "new_guards"
        elif path.startswith(("apps/", "platforms/")):
            group = "integration"
        elif path.startswith("src/"):
            group = "existing_core"
        elif path.startswith("sdk/"):
            group = "sdk"
        elif path.startswith(("tools/", "tests/", "components/resource-guards/tests/")):
            group = "tests_tools"
        else:
            group = "manifest"
        files.append([group, path, int(add), int(delete)])
    write("files", "scope file added removed", files)
    write(
        "change",
        "scope files added removed",
        [
            [key, len(v), sum(int(x[2]) for x in v), sum(int(x[3]) for x in v)]
            for key, v in [
                (key, [r for r in files if r[0] == key])
                for key in sorted({r[0] for r in files})
            ]
        ],
    )
    ids = {}
    for group, path in [
        ("async", "tools/r31/contracts.csv"),
        ("migration", "tools/r33/contracts.csv"),
    ]:
        for r in rows(ROOT / path):
            assert r["id"] not in ids and all(r.values())
            ids[r["id"]] = (group, path, r)
    assert len(ids) == 20
    deps = {k: r[2]["depends"].split() for k, r in ids.items()}

    def visit(k, path):
        if k in path:
            raise ValueError(k)
        if k not in deps:
            return {k}
        return set().union(*(visit(n, path + [k]) for n in deps[k]))

    write(
        "contracts",
        "version scenario operation authority guarantees inputs source digest",
        [
            [
                PIN,
                g,
                k,
                r["authority"],
                r["guarantees"],
                "+".join(sorted(visit(k, []))),
                p,
                digest(ROOT / p),
            ]
            for k, (g, p, r) in ids.items()
        ],
    )
    assert len({tuple(v[2].values())[1:] for v in ids.values()}) == 20
    write(
        "guards",
        "arch mode configurations possible kept omitted",
        [
            [
                arch,
                mode,
                len(entries),
                2 * len(entries),
                sum(cost),
                2 * len(entries) - sum(cost),
            ]
            for arch in ("arm", "ia32")
            for mode in ("full", "manual", "auto")
            for entries in [
                [
                    r
                    for r in rows(A / "comparison" / arch / "matrix.csv")
                    if r["case"] != "edge" and r["mode"] == mode
                ]
            ]
            for cost in [
                [dict(none=0, ready=1, book=1, both=2)[r["guards"]] for r in entries]
            ]
        ],
    )


def local():
    from statistics import median

    timing = rows(A / "timings.csv")
    assert len(timing) == 432
    summary = []
    for new, prev in zip(rows(A / "summary.csv"), rows(B / "summary.csv"), strict=True):
        key = new["change"]
        costs = []
        for method in ("full", "manual", "contract"):
            group = [r for r in timing if r["change"] == key and r["mode"] == method]
            assert (
                len(group) == 24
                and len({(r["case"], r["repeat"]) for r in group}) == 24
            )
            assert {r["words"] for r in group} == {
                new["full_words" if method == "full" else "local_words"]
            }
            t = (
                median([int(r["selection_ns"]) + int(r["execution_ns"]) for r in group])
                / 1e6
            )
            assert round(t, 4) == float(new[method + "_ms"])
            costs.append(round(t, 4))
        assert all(
            new[f] == prev[f]
            for f in ("change", "full_words", "local_words", "saved_pct")
        )
        summary.append(
            [
                key,
                new["saved_pct"],
                *costs,
                prev["contract_ms"],
                round(costs[2] - costs[0], 4),
            ]
        )
    write(
        "validation",
        "change saved_pct full_ms manual_ms contract_ms previous_contract_ms delta_ms",
        summary,
    )
    tests = rows(A / "faults.csv")
    assert len(tests) == 30 and all(r["local"] == r["full"] for r in tests)
    assert sum(r["full"] == "failed" for r in tests) == 8
    assert sum(r["observed"] == "failed" for r in rows(A / "recovery.csv")) == 4
    assert len(rows(A / "diagnostics.csv")) == 37
    diag = {r["case"]: r for r in rows(A / "diagnostics.csv")}
    assert diag["known-pool"]["observed"] == "none"
    for arch in ("arm", "ia32"):
        folder = A / "sampler" / arch
        assert data(folder / "tail/uart.json") == data(folder / "bitmap/uart.json")
        assert "stale evidence bitmap" in (folder / "tail/admission.txt").read_text()
    combined = []

    def result(name, stage, path, n, value, label):
        combined.append([name, stage, n, value, label, "rebuild/" + path])

    for mode in ("E", "F3"):
        subset = [r for r in rows(A / "assembly.csv") if r["case"] == mode]
        bad = [r for r in subset if r["legal"] == "False"]
        result(
            mode,
            "assembly",
            "assembly.csv",
            len(bad),
            sum(r["accepted"] == "True" for r in bad),
            "admitted without protection",
        )
        good = [r for r in subset if r["legal"] == "True"]
        result(
            mode,
            "assembly",
            "assembly.csv",
            len(good),
            sum(r["accepted"] != "True" for r in good),
            "legal refused",
        )
    result(
        "external-pools",
        "auto",
        "sampler",
        2,
        1,
        "unregistered Tail rejected on both ports",
    )
    manual = [r for r in rows(A / "selection.csv") if r["mode"] == "manual"]
    result(
        "manual-evidence",
        "assembly",
        "selection.csv",
        len(manual),
        sum(r["accepted"] == "0" for r in manual),
        "deny missing evidence",
    )
    result(
        "P-negative",
        "test",
        "faults.csv",
        len(tests),
        sum(r["full"] == "failed" for r in tests),
        "expected failing unit invocations",
    )
    missed = [
        r
        for r in rows(A / "recovery.csv")
        if r["scenario"] == "incomplete" and r["unit"] == "handoff"
    ]
    result(
        "P-missing-edge",
        "test",
        "recovery.csv",
        len(missed),
        sum(r["observed"] == "ok" for r in missed),
        "handoff missed",
    )
    for pool, at, desc in [
        ("refuse", 6, "retry"),
        ("corrupt", 7, "no false confirmation"),
    ]:
        successes = []
        for arch in ("arm", "ia32"):
            path = A / "switch" / arch / ("preempt-Ring-" + pool) / "uart.json"
            log = data(path)
            assert log[at - 1][1].startswith("ff")
            successes.append(
                (log[6][1].startswith("2901004e") and log[7][1] == "2e010000")
                if at == 6
                else log[7][1] == "ff010008"
            )
        assert all(successes)
        result(
            "edge-" + pool, "runtime", "switch", len(successes), sum(successes), desc
        )
    for stage in ("28", "30", "35"):
        records = [r for r in rows(A / "port.csv") if r["stage"] == stage]
        result(
            "retired-frame-R" + stage,
            "replay",
            "port.csv",
            sum(int(r["exits"]) for r in records),
            sum(int(r["late_access"]) for r in records),
            "late writes",
        )
    commands = [r for f in (A / "regression").glob("*-run.csv") for r in rows(f)]
    result(
        "regression",
        "commands",
        "regression",
        len(commands),
        sum(r["exit"] != "0" for r in commands),
        "unexpected exit",
    )
    write("outcomes", "suite boundary denominator observed meaning source", combined)


def main():
    assert __debug__ and Path.cwd() == ROOT
    archive()
    paired()
    primary()
    operations()
    path_cost()
    scope()
    local()
    print("R36 evidence and measurements PASS")


if __name__ == "__main__":
    main()
