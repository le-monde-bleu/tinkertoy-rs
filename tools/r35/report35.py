"""Read-only reconstruction of unit coverage, selected cost and hardware boundaries."""

import json, statistics, csv
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench35 as b
from model35 import *

R = b.ROOT


def exact(name, rows):
    actual = list(csv.reader(b.read(R / name).splitlines()))[1:]
    assert actual == [[str(x) for x in r] for r in rows], name


def cost(table, scope):
    checks = b.data("unit_runs.csv")
    timings = b.data("timings.csv")
    assert len(checks) == 4 * 7 * 6 and len(timings) == 4 * 6 * 3 * 6
    ledger = {(r["case"], r["config"], r["unit"]): r for r in checks}
    assert len(ledger) == len(checks)
    out = []
    summary = []
    for r in cases:
        name = r["case"]
        if name not in b.changes:
            continue
        aggregate = {}
        for c in "QTEP":
            a, d = b.pair(c, r)
            for config in (a, d):
                for u in b.host:
                    row = ledger[c, b.payload(config, []).strip(), u]
                    assert row["result"] == "ok" and int(row["words"]) == b.count(
                        config, u
                    )
                    assert row["receipt"] == b.key(config, u, scope)
            for u in set(b.host) - set(manual(r)):
                assert b.key(a, u, scope) == b.key(d, u, scope)
            for method in b.methods:
                group = [
                    v
                    for v in timings
                    if (v["case"], v["change"], v["mode"]) == (c, name, method)
                ]
                assert len(group) == 6 and sorted(
                    int(v["repeat"]) for v in group
                ) == list(range(6))
                chosen = b.host if method == "full" else manual(r)
                n = sum(b.count(d, u) for u in chosen)
                assert all(
                    v["units"] == "+".join(chosen) and int(v["words"]) == n
                    for v in group
                )
                selection = [int(v["selection_ns"]) for v in group]
                totals = [int(v["execution_ns"]) + x for v, x in zip(group, selection)]
                assert min(selection) > 0 and min(totals) > 0
                out.append(
                    [
                        c,
                        name,
                        method,
                        len(chosen),
                        n,
                        statistics.median(selection),
                        statistics.median(totals),
                        min(totals),
                        max(totals),
                    ]
                )
                aggregate.setdefault(method, []).extend(totals)
        full = sum(b.count(d, u) for u in b.host)
        local = sum(b.count(d, u) for u in manual(r))
        summary.append(
            [
                name,
                full,
                local,
                round((1 - local / full) * 100, 2),
                *[round(statistics.median(aggregate[m]) / 1e6, 4) for m in b.methods],
            ]
        )
    table(
        "cost.csv",
        "case change mode units words median_selection_ns median_total_ns min_ns max_ns",
        out,
    )
    table(
        "summary.csv",
        "change full_words local_words saved_pct full_ms manual_ms contract_ms",
        summary,
    )


def board(table, measure):
    rows = []
    for arch in ("arm", "ia32"):
        src = R / "sampler" / arch
        tail = src / "tail"
        assert b.read(tail / "lib.rs") == b.read(b.HERE / "tail.rs")
        assert "stale evidence bitmap" in b.read(tail / "admission.txt")
        for f in ("system.toml", "uart.json"):
            assert b.read(src / "bitmap" / f) == b.read(tail / f)
        for mode in ("bitmap", "tail"):
            values = measure(src / mode / "monitor.elf", arch)
            rows.append([arch, mode, *values])
    table("provider.csv", "arch pool file static_or_loaded msp task", rows)
    # Re-evaluate port-specific lifecycle evidence independently of cost trials.
    frames = json.loads(b.read(R / "frames.json"))
    traces = []
    for arch in ("arm", "ia32"):
        for stage in (28, 30, 35):
            if stage == 35:
                (row,) = [
                    r
                    for r in frames["runs"]
                    if r["arch"] == arch and r["case"] == "default/full"
                ]
                late = sum(
                    e["release"][-1][0] != "returned" or not e["frame_accesses"]
                    for e in row["events"]
                )
            else:
                (row,) = [
                    r
                    for r in frames["historical"]
                    if r["arch"] == arch and r["stage"] == stage
                ]
                late = sum(
                    any(x[0] in ("read", "write") for x in events[1:])
                    for events in row["events"]
                )
            assert len(row["events"]) == 6 and late == (6 if stage == 28 else 0)
            traces.append([stage, arch, 6, late, row["sha256"]])
    table("port.csv", "stage arch exits late_access sha256", traces)
    # Compare the R33 operation closures to an independent expected set for each change.
    ops = b.data("dependencies.csv")
    assert len(ops) == 9
    expected = {
        "ready_store": "admit choose withdraw rotate publish save retire reclaim",
        "policy": "admit choose withdraw rotate publish save retire reclaim",
        "book": "reserve publish save retire reclaim",
        "controller": "publish save retire reclaim",
        "port": "save retire reclaim",
    }
    masks = []
    for p, items in expected.items():
        for op in ops:
            u = op["operation"]
            affected = p in op["providers"].split("+")
            assert affected == (u in items.split())
            masks.append([p, u, int(affected)])
    table("migration_impact.csv", "changed operation invalidate", masks)


def check(table, measure):
    scope = b.design()
    assert json.loads(b.read(R / "scope.json")) == scope
    scope = b.pack(scope)
    exact("invalidation.csv", b.labels(scope))
    faults = b.data("faults.csv")
    observed = set()
    assert len(faults) == 30 and len({(v["fault"], v["unit"]) for v in faults}) == 30
    for v in faults:
        assert v["full"] == v["local"] and v["full"] in ("failed", "ok")
        driver = "pool" if v["fault"] == "handoff" else v["fault"]
        r = next(r for r in cases if r["case"] == "fault-" + driver)
        assert int(v["chosen"]) == int(v["unit"] in manual(r))
        if v["full"] == "failed":
            assert v["chosen"] == "1" and v["diagnostic"] != "-"
            observed.add((v["fault"], v["unit"]))
    assert observed == {
        ("queue", "fifo"),
        ("queue", "channel"),
        ("pool", "pool"),
        ("pool", "handoff"),
        ("handoff", "handoff"),
        ("channel", "channel"),
        ("commit", "protocol"),
        ("commit", "handoff"),
    }
    exact(
        "missing.csv",
        b.ablate(
            scope,
            [
                (
                    r["fault"],
                    r["unit"],
                    r["chosen"],
                    r["full"],
                    r["local"],
                    r["diagnostic"],
                )
                for r in faults
            ],
        ),
    )
    assert "2 passed; 0 failed; 0 ignored" in b.read(R / "extension-miri.txt")
    cost(table, scope)
    board(table, measure)
    paired(table)
    print("R35 local/full, receipt and fault checks PASS")


def paired(table):
    rows=[]
    for name, arch in [("resources.csv",""), ("comparison/arm/matrix.csv","arm"), ("comparison/ia32/matrix.csv","ia32")]:
        old=list(csv.DictReader(b.read(R.parent/"r34"/name).splitlines()))
        new=b.data(name)
        assert len(old)==len(new)==(27 if arch else 8)
        for left,right in zip(old,new,strict=True):
            for k in ("case","mode","guards","arch"):
                assert left.get(k)==right.get(k)
            for field in ("file","static_or_loaded","msp","task"):
                assert left[field]==right[field]
                if left[field]:
                    rows.append([arch or left["arch"],left["case"],left.get("mode","control"),field,left[field],right[field],0])
    table("paired.csv","arch case mode measure r34 r35 delta",rows)
