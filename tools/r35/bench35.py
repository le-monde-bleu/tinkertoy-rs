"""Compare exact manual, full and contract rechecks against independent unit executions."""

import csv, hashlib, json, statistics, subprocess as sp, sys, time, itertools
from pathlib import Path
from model35 import cases, units, manual, variant, deps, select, roots
from build import BIN, HERE, ROOT, read, generate

host = units[:-1]
assert units[-1] == "frame"
changes = ("queue", "pool", "both", "capacity", "single", "drain")
methods = ("full", "manual", "contract")
reps = 6


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def pack(x):
    return sha(json.dumps(x, sort_keys=True))


def write(name, fields, rows):
    with (ROOT / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(rows)


def data(name):
    return list(csv.DictReader(read(ROOT / name).splitlines()))


def design():
    for line in read(ROOT / "design.sha256").splitlines():
        expected, name = line.split()
        assert sha(read(HERE / name)) == expected
    # Cache invalidation on changes outside the recorded replacement experiment.
    files = [
        *HERE.glob("*.rs"),
        *(
            Path("tools/r31") / f
            for f in ("oracle.rs", "contracts.csv", "model31.py", "prototype.rs")
        ),
        HERE / "model35.py",
        HERE / "changes.csv",
        HERE / "build.py",
        HERE / "bench35.py",
        Path("Cargo.toml"),
        Path("components/control/Cargo.toml"),
    ]
    for folder in ["src", "components/control/src", "components/pool/src"]:
        files.extend(
            p
            for p in Path(folder).rglob("*")
            if p.suffix in {".rs", ".toml"} and "target" not in p.parts
        )
    return {f.as_posix(): sha(read(f)) for f in sorted(files)}


def key(d, u, scope, edges=deps):
    return pack(
        [
            scope,
            u,
            {p: d[p] for p in edges[u]},
            d["app"],
            d["interface"],
            d["toolchain"],
        ]
    )


def pair(c, r):
    a = dict(roots, control=c)
    if r["case"] in ("capacity", "fault-pool"):
        a["storage"] = "Tail"
    if r["case"] == "fault-queue":
        a["queue"] = "Shift"
    b = variant(c, r)
    if r["case"] == "capacity":
        b["storage"] = "Tail"
    return a, b


def cache(a, scope):
    return {u: key(a, u, scope) for u in units}


def plan(a, b, proofs, scope, edges=deps):
    changed = select(a, b, edges)
    if changed == units:
        return units
    return [
        u for u in units if u in changed or proofs.get(u) != key(b, u, scope, edges)
    ]


def labels(scope):
    rows = []
    for r in cases:
        a, b = pair("P", r)
        chosen = plan(a, b, cache(a, scope), scope)
        assert chosen == manual(r), (r, chosen)
        for u in units:
            causes = sorted(x for x in deps[u] if a.get(x) != b.get(x))
            reason = "reuse" if u not in chosen else "+".join(causes) or "fallback"
            rows.append(
                [
                    r["case"],
                    u,
                    "+".join(sorted(deps[u])),
                    reason,
                    int(u in chosen),
                    int(u in manual(r)),
                ]
            )
    # A valid old proof for the wrong unit or old scope must not be reused.
    a = dict(roots)
    for u in units:
        proofs = cache(a, scope)
        del proofs[u]
        assert plan(a, a, proofs, scope) == [u]
        proofs[u] = "stale"
        assert plan(a, a, proofs, scope) == [u]
    assert plan(a, a, cache(a, scope), "different") == units
    return rows


def cmd(c, bug=""):
    return BIN / (c + bug + (".exe" if sys.platform == "win32" else ""))


def payload(b, work):
    q = "Shift" if b["queue"] == "Broken" else b["queue"]
    p = (
        "Large"
        if b["capacity"] == "3"
        else "Tail" if b["storage"] == "Corrupt" else b["storage"]
    )
    return " ".join([q, p, b["wire"], *work]) + "\n"


def count(b, u):
    return dict(
        fifo=6561,
        pool=(int(b["capacity"]) + 2) ** 7,
        protocol=117649,
        exhaustion=65535,
        handoff=378,
        channel=46656,
        frame=6,
    )[u]


def run(c, bug, b, u):
    res = sp.run([cmd(c, bug)], input=payload(b, [u]), capture_output=True, text=True)
    if res.returncode:
        if (bug, u) == ("commit", "handoff"):
            assert (
                "src/main.rs:151:" in res.stderr
                and "called `Option::unwrap()` on a `None` value" in res.stderr
            )
            assert (
                "try_consume(2, |n| p.put(n)).unwrap()" in generate(c).splitlines()[150]
            )
            return "failed", "commit retry returned None after refusal"
        assert "panicked at" in res.stderr and "assertion" in res.stderr, res.stderr
        return "failed", next(
            t.strip() for t in res.stderr.splitlines() if "assertion" in t
        )
    assert int(res.stdout.split()[0]) == count(b, u)
    return "ok", "-"


def faults(scope):
    records = []
    for bug, driver in [
        ("queue", "queue"),
        ("pool", "pool"),
        ("handoff", "pool"),
        ("channel", "channel"),
        ("commit", "commit"),
    ]:
        r = next(r for r in cases if r["case"] == "fault-" + driver)
        a, b = pair("P", r)
        chosen = plan(a, b, cache(a, scope), scope)
        for u in host:
            base, _ = run("P", "", a, u)
            assert base == "ok"
            actual, why = run("P", bug, b, u)
            local = run("P", bug, b, u)[0] if u in chosen else base
            assert local == actual, (bug, u, local, actual)
            records.append([bug, u, int(u in chosen), actual, local, why])
    return records


def trial(scope):
    records = []
    checks = []
    for c in "QTEP":
        # Validate every baseline independently before using its receipts.
        seen = set()
        verified = {}
        for r in cases:
            if r["case"] not in changes:
                continue
            a, b = pair(c, r)
            for d in (a, b):
                config = payload(d, []).strip()
                if config in seen:
                    continue
                seen.add(config)
                for u in host:
                    ok, _ = run(c, "", d, u)
                    assert ok == "ok"
                    verified.setdefault(config, {})[u] = key(d, u, scope)
                    checks.append([c, config, u, count(d, u), key(d, u, scope), ok])
        jobs = []
        for i, order in enumerate(itertools.permutations(methods)):
            for r in cases:
                if r["case"] not in changes:
                    continue
                a, b = pair(c, r)
                proofs = verified[payload(a, []).strip()].copy()
                # Port execution is accounted separately, outside the six host units.
                assert a["port"] == b["port"] == "arm"
                proofs["frame"] = key(a, "frame", scope)
                after = verified[payload(b, []).strip()]
                assert {u for u in host if proofs[u] != after[u]} == set(manual(r))
                for mode in order:
                    start = time.perf_counter_ns()
                    chosen = (
                        host
                        if mode == "full"
                        else (
                            manual(r) if mode == "manual" else plan(a, b, proofs, scope)
                        )
                    )
                    cost = time.perf_counter_ns() - start
                    assert chosen == (host if mode == "full" else manual(r))
                    jobs.append((r["case"], i, mode, b, chosen, cost))
        # One resident process per implementation; include every ordering once.
        lines = sp.check_output(
            [cmd(c)],
            input="".join(payload(b, w) for _, _, _, b, w, _ in jobs),
            text=True,
        ).splitlines()
        for (name, i, mode, b, w, cost), line in zip(jobs, lines, strict=True):
            n, ns = map(int, line.split())
            assert n == sum(count(b, u) for u in w)
            records.append([c, name, i, mode, "+".join(w), n, ns, cost])
        print(c, "validated", len(jobs), flush=True)
    write("unit_runs.csv", "case config unit words receipt result", checks)
    write(
        "timings.csv",
        "case change repeat mode units words execution_ns selection_ns",
        records,
    )


def ablate(scope, rows):
    r = next(r for r in cases if r["case"] == "fault-pool")
    a, b = pair("P", r)
    missing = {**deps, "handoff": deps["handoff"] - {"storage"}}
    weak = plan(a, b, cache_with(a, scope, missing), scope, missing)
    assert weak == ["pool"]
    actual = {u: outcome for bug, u, _, outcome, _, _ in rows if bug == "handoff"}
    assert actual["handoff"] == "failed" and actual["pool"] == "ok"
    # Disable all such reuse when a missing path is detected.
    restored = plan(a, b, {}, scope)
    assert restored == units
    return [["missing-storage", "+".join(weak), "miss", "+".join(restored), "detected"]]


def cache_with(a, scope, edges):
    return {u: key(a, u, scope, edges) for u in units}


if __name__ == "__main__":
    assert __debug__
    inputs = design()
    scope = pack(inputs)
    (ROOT / "scope.json").write_text(
        json.dumps(inputs, sort_keys=True, indent=2) + "\n", newline="\n"
    )
    write(
        "invalidation.csv",
        "case unit dependencies reason contract manual",
        labels(scope),
    )
    rows = faults(scope)
    write("faults.csv", "fault unit chosen full local diagnostic", rows)
    write(
        "missing.csv",
        "ablation selected result fallback recovered",
        ablate(scope, rows),
    )
    if "--audit" not in sys.argv:
        trial(scope)
