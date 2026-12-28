"""Replay the N27 checks in N28 paths and add registration, cost and mutation audits."""

from pathlib import Path as P
import sys, json, statistics, itertools
import assess, registry28
import experiment28 as experiments

assert __debug__
sys.path.insert(0, "tools/n27")
code = P("tools/n27/check.py").read_text().rsplit('if __name__ == "__main__":', 1)[0]
for a, b in [
    ("tools/n27/prepare.py", "tools/n28/prepare.py"),
    ("target/n27run", "target/n28run"),
    ("audit27", "audit28"),
    ('root / "n26"', 'root / "n27"'),
    ("open-assembly/n26/manifest", "open-assembly/n27/manifest"),
    (
        "18dc7bb011ae10a1e35b0047f3434d66aa1b7979",
        "0b4f664ac7f96bed24e67236d6c36f290becb1a9",
    ),
    ("PASS N26 inputs", "PASS N27 inputs"),
    ('folder = old / "history"', 'folder = root / "n26/history"'),
    (
        "assert sum(runs.values()) == 251",
        r'runs["substitutions"]=112\n    runs["ad"]=20\n    runs["central"]=2\n    assert sum(runs.values()) == 385',
    ),
]:
    assert code.count(a) == 1, a
    code = code.replace(a, b)
exec(compile(code, "N27 checks", "exec"))


def paired():
    data = get(out / "timings.json")
    assert data.keys() == experiments.manual.keys()
    kinds = ("full", "hand", "selected")
    result = {}
    for name, record in data.items():
        items = record["orders"]
        assert [tuple(v[0] for v in run) for run in items] == [
            kinds,
            *itertools.permutations(kinds),
        ]
        assert record["compile_us"] > 0
        pairs = {}
        for kind in kinds:
            times = [(ns, us) for run in items[1:] for k, ns, us in run if k == kind]
            assert len(times) == 6 and min(t[1] for t in times) > 0
            pairs[kind] = dict(
                select_ns=statistics.median(t[0] for t in times),
                test_us=statistics.median(t[1] for t in times),
            )
        result[name] = pairs
    return result


def replacement_sizes():
    pairs = {}
    for arch in ("arm", "ia32"):
        for name, case, flags in [
            ("queue", 29, "shift"),
            ("pool", 30, "slots"),
            ("controller", 23, "dynamic"),
            ("method", 31, "inline-stage"),
            ("queue pool", 28, "shift slots"),
            ("wire", 28, "one-buffer one-shot private single-peer"),
        ]:
            before = "sampler-12" if name == "wire" else "pipeline-31"
            after = before.split("-")[0] + "-" + str(case)
            folder = "inline-" + arch if name == "method" else arch
            for path in (old, out):
                left = get(path / arch / (before + ".json"))
                right = get(path / folder / (after + ".json"))
                assert set(left["features"]) == ({"one-buffer", "private"} if name == "wire" else set())
                assert set(right["features"]) == set(flags.split())
                assert left["no_heap"] and right["no_heap"]
                row = verify.pair(left["sizes"], right["sizes"])
                k = arch + "/" + name
                if path == old:
                    pairs[k] = row
                else:
                    assert row == pairs[k]
    return pairs


def cases28():
    registry28.audit(get(out / "registry.json"))
    result = assess.check()
    assess.controls()
    result["paired"] = paired()
    result["target"] = replacement_sizes()
    emit("evaluation.json", result)
    print(
        "PASS 6 substitutions, 7 internal faults, 6 replacement faults, A-D, Q+ and 7 fallback cases"
    )


if __name__ == "__main__":
    original()
    host()
    historical()
    cases28()
    new_probes()
    edge_tests()
    audit.proof()
    audit.symbols()
    pipeline()
    sp.run([sys.executable, "-B", "target/n28run/verify.py", *sys.argv[1:]], check=True)
    compare()
    verify.manifest()
    assert get(out / "manifest.json")["base"] == base
    print("PASS N28 full replay")
