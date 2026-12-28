"""Replay the local selection experiment and conservative fallback policy."""

import json, hashlib, difflib, subprocess as sp, sys
from pathlib import Path as P
import experiment28 as r
from negative import variants

assert __debug__


def read(name):
    return json.loads((r.out / name).read_bytes())


def approved(graph, changes, registered, baseline):
    # No inferred edges. Changed schemas and incomplete or stale receipts fail closed.
    if graph != r.deps or registered != baseline or set(registered) != r.known:
        return sorted(r.deps)
    return r.select(changes, graph)


def check():
    raw = read("swaps.json")
    assert raw["dependencies"] == r.deps
    cases = raw["rows"]
    neg = read("negative.json")
    assert set(neg) == set(variants) and set(cases) == {x[0] for x in r.cases()}
    expected = sorted(r.deps)

    def source(f):
        if f == r.d:
            f = "tools/resource-lab/src/model/d.rs"
        if f == r.model:
            f = "tools/resource-lab/src/model.rs"
        return P(f).read_text(encoding="utf8")

    def diff(s, t):
        return list(
            difflib.unified_diff(s.splitlines(), t.splitlines(), n=0, lineterm="")
        )

    def apply(s, edits):
        for a, b in edits:
            assert s.count(a) == 1
            s = s.replace(a, b)
        return s

    files = {k: [r.app] for k in r.replacements}
    files.update(
        session=[r.gate],
        machine=[r.model],
        d=[r.d],
        epoch=["tools/n28/lab/src/strong.rs"],
        transfer=[r.transfer],
    )
    baseline = {
        k: hashlib.sha256("".join(map(source, v)).encode()).hexdigest()
        for k, v in files.items()
    }
    assert set(baseline) == r.known
    fallback = {}
    for k, g, c, b in [
        ("unknown", r.deps, {"new"}, baseline),
        (
            "missing-root",
            r.deps,
            {"queue"},
            {k: v for k, v in baseline.items() if k != "pool"},
        ),
        (
            "missing-unit",
            {k: v for k, v in r.deps.items() if k != "inbox"},
            {"queue"},
            baseline,
        ),
        ("omitted-edge", dict(r.deps, inbox="reuse"), {"queue"}, baseline),
        ("cycle", dict(r.deps, stage="pipeline"), {"controller"}, baseline),
        ("drift", r.deps, {"pool"}, dict(baseline, pool="changed")),
        ("unregistered", r.deps, set(), baseline),
    ]:
        fallback[k] = approved(g, c, b, baseline)
        assert fallback[k] == expected

    def evaluate(name, item, changes, hand, required):
        local = approved(r.deps, changes, baseline, baseline)
        assert hand == local
        for kind, tests in (("full", expected), ("selected", local), ("hand", hand)):
            obs = item[kind]
            assert sorted(obs["cases"]) == tests and obs["us"] > 0
            assert set(obs["cases"].values()) <= {"ok", "FAILED"}
            assert (
                sorted(k for k, v in obs["cases"].items() if v == "FAILED")
                == obs["fail"]
                == item["full"]["fail"]
            )
            assert required in obs["fail"] if required else not obs["fail"]
        if required:
            assert required in item["diagnostic"]
        else:
            assert item["miri"] == expected and item["miri_us"] > 0
        return dict(
            cases=len(local),
            failed=item["full"]["fail"],
            compile_us=item["compile_us"],
            **{mode: item[mode]["us"] for mode in ("full", "hand", "selected")},
        )

    rows = {}
    for name, file, edits, changes, hand, path, detector in r.cases():
        q = cases[name]
        s = source(file)
        lines = diff(s, apply(s, edits))
        assert (
            q["file"] == (file if edits else None)
            and q["diff"] == lines
            and q["witness"] == path
        )
        assert q["added"] == sum(x.startswith("+") for x in lines[2:]) and q[
            "removed"
        ] == sum(x.startswith("-") for x in lines[2:])
        assert q["roots"] == sorted(changes) and q["manual"] == q["local"] == hand
        rows[name] = evaluate(name, q, changes, hand, detector)
    for name, (p, a, b, test) in variants.items():
        q = neg[name]
        old = {f: source(f) for f in (p, r.app)}
        new = dict(old)
        for k in name.split():
            new[r.app] = apply(new[r.app], r.replacements[k])
        new[p] = apply(new[p], [(a, b)])
        assert q["diff"] == {f: diff(old[f], new[f]) for f in old}
        rows["negative-" + name] = evaluate(
            name, q, set(name.split()), sorted(r.manual[name].split()), test
        )
    # Independent negative control: suppress transitive consumers.
    missed = {
        name: sorted(set(q["full"]["fail"]) - {"fifo_order", "reuse"})
        for name, q in neg.items()
        if name == "queue pool"
    }
    assert missed == {"queue pool": ["inbox", "joined"]}
    groups = {}
    for key, names in [
        ("legal", list(r.manual)),
        ("internal", [k for k in rows if k.startswith("fault-")]),
        ("replacement", ["negative-" + k for k in neg]),
    ]:
        groups[key] = {
            k: sum(rows[n][k] for n in names)
            for k in ("compile_us", "full", "hand", "selected", "cases")
        }
        groups[key]["all"] = len(names) * len(expected)
    return dict(
        rows=rows,
        groups=groups,
        inputs=baseline,
        fallback=fallback,
        missed=missed,
        edges=sum(len(x.split()) for x in r.deps.values()),
    )


def controls():
    c = read("controls28.json")
    for group in ("host", "miri"):
        for mode in ("a", "b", "c", "d", "central"):
            x = c[group + "-" + mode]
            n = (3 if group == "host" else 2) if mode == "central" else 5
            assert x[-1].startswith(f"test result: ok. {n} passed; 0 failed;")
            assert len([l for l in x[:-1] if l.startswith("test ")]) == n
    assert c["ok"] == [] and c["late"] == ["E0382"] and c["unstopped"] == ["E0308"]
    assert (
        c["ad"]
        == sp.check_output(
            [
                sys.executable,
                "-B",
                "tools/resource-lab/check.py",
                "results/resource-lab",
            ],
            text=True,
        ).splitlines()
    )


if __name__ == "__main__":
    print(check()["groups"])
    controls()
