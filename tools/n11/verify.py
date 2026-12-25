"""Audit open composition and rerun stack analysis without booting an ELF."""

from pathlib import Path as P
import sys, hashlib, csv, gzip, json, collections, re, tomllib
from expected import trace

sys.path.insert(0, "tools/n10")
from boot import sha
import active_report

assert __debug__
record = sys.argv[1:] in (["--record"], ["--record-new"])
out = P("results/open-assembly/n11")
prior = out.parent / "n10"


def read(p):
    return json.loads(p.read_bytes())


def load(name):
    return read(out / name)


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(name, obj):
    if record:
        (out / name).write_text(
            json.dumps(obj, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    assert load(name) == obj, name


def live(p):
    return [
        l.strip()
        for l in p.read_text().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


facade = P("components/composition")
app = P("examples/n11/relay")
files = {
    p.as_posix(): digest(p)
    for d in (facade, app, P("tools/n11"))
    for p in d.rglob("*")
    if p.is_file() and not set(p.parts) & {"target", "__pycache__", "cargo-home"}
}
check("sources.json", files)
for f, h in read(prior / "sources.json").items():
    assert digest(P(f)) == h, f
budget = read(prior / "budget.json")["totals"]
rust = [
    l
    for path in files
    if path.startswith(str(facade.as_posix()) + "/") and path.endswith(".rs")
    for l in live(P(path))
]
assert not any(re.search(r"\bunsafe\b|\b(?:global_)?asm!", l) for l in rust)
budget["runtime"] += len(rust)
budget["lines"] += len(rust)
budget["traits"] += sum(bool(re.search(r"\bpub\s+trait\s", l)) for l in rust)
budget["macros"] += sum("macro_rules!" in l for l in rust)
assert budget["lines"] <= 10423
manifest = tomllib.loads((facade / "Cargo.toml").read_text())
assert (
    list(manifest["dependencies"]) == ["tinkertoy-rs"]
    and not (facade / "build.rs").exists()
)
check(
    "budget.json",
    dict(
        totals=budget,
        added=len(rust),
        since_n9=budget["lines"] - 9476,
        remaining=10423 - budget["lines"],
        framework_edges=13 + len(manifest["dependencies"]),
        example=len(live(app / "application/src/lib.rs")),
        tests=len(live(app / "application/src/tests.rs")),
    ),
)
variants = {
    "default",
    "array",
    "priority",
    "priority,array",
    "compact",
    "pipeline",
    "pipeline,array",
}
tests = load("tests.json")
assert len(tests) == 14
names = {
    "route",
    "rejected_initializer_and_recycling",
    "duplicate_wake_and_invalid_id",
    "rejected_candidate_returns_stack",
    "vacant_queue_candidate_stops",
    "bounded_inbox_retains_accepted_jobs",
    "queue_rejection_refunds_pool",
}
for runner in ["host", "miri"]:
    assert {r["features"] for r in tests if r["runner"] == runner} == variants
for r in tests:
    assert r["exit"] == 0 and set(r["passed"]) == names | (
        {"replace_worker"} if "pipeline" in r["features"] else set()
    )
summary = []
for arch in ["arm", "ia32"]:

    def get(m):
        return load(f"{arch}-{m}.json")

    rejected = get("rejects")
    for k, msg in [
        ("private", "E0616"),
        ("wake", "Wake"),
        ("tick", "Tick"),
        ("storage", "Fits<2, 4>"),
    ]:
        assert msg in rejected[k]
    for mode in ["base", "hand", "open", "init", "tune", "size"]:
        images = get(mode)
        assert set(images) == (
            {"default", "priority,array", "pipeline"}
            if mode in ("tune", "size")
            else variants
        )
        kit = get(mode + "-kit")
        assert not any(
            k.startswith(("apps/", "systems/", "sdk/", "examples/")) for k in kit
        )
        if mode == "hand":
            assert kit == get("base-kit")
        if mode == "open":
            assert set(kit) == set(get("base-kit")) | {
                "components/composition/src/lib.rs",
                "components/composition/Cargo.toml",
            }
            for f in [
                "components/composition/Cargo.toml",
                "components/composition/src/lib.rs",
            ]:
                assert digest(P(f)) == kit[f]
            for f, h in get("base-kit").items():
                assert kit[f] == h
        for key, item in images.items():
            assert item["trace"] == trace(key).hex() and len(item["sha"]) == 64
            assert not any("rust_alloc" in s for s in item["symbols"])
            if mode == "open":
                has_tick = not (key == "compact" or "pipeline" in key)
                assert any("time_slice" in s for s in item["symbols"]) == has_tick
                assert any("relay_logic..Array" in s for s in item["symbols"]) == (
                    "array" in key
                )
            if arch == "arm":
                p = out / ("n11-arm-" + mode + "-" + key.replace(",", "-") + ".gz")
                assert item["meta"]["sha256"] == item["sha"]
                assert (
                    active_report.replay(item["meta"], gzip.decompress(p.read_bytes()))
                    == item["active"]
                )
                assert (item["active"]["exception_entries"].get("15", 0) >= 2) == (
                    key not in ["compact", "pipeline", "pipeline,array"]
                )
            else:
                assert item["sizes"][2:] == ["", ""]
    for key in sorted(variants):
        old, hand, first, new = [get(m)[key] for m in ["base", "hand", "init", "open"]]

        def vals(r):
            return r["sizes"] + [r.get("active", {}).get("joint", "")]

        if arch == "arm":
            assert vals(first)[1:] == vals(new)[1:]
        assert vals(first)[0] > vals(new)[0]
        summary.append(
            [arch, key]
            + vals(old)
            + vals(hand)
            + vals(new)
            + [y - x if x != "" else "" for x, y in zip(vals(old), vals(new))]
            + [y - x if x != "" else "" for x, y in zip(vals(hand), vals(new))]
            + [vals(first)[0] - vals(new)[0]]
        )
if record:
    with (out / "sizes.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            ["arch", "case"]
            + [
                p + "_" + k
                for p in ["base", "hand", "open", "vs_base", "vs_hand"]
                for k in ["file", "static_or_loaded", "msp", "task", "joint"]
            ]
            + ["saved_vs_first"]
        )
        w.writerows(summary)
assert [list(x.values()) for x in rows(out / "sizes.csv")] == [
    [str(c) for c in r] for r in summary
]
for f in ("matched", "external"):
    old, new = read(prior / (f + ".json")), load("n10/" + f + ".json")
    assert set(old) == set(new)
    for key, v in old.items():
        for k in ["sizes", "trace" if f == "matched" else "history"]:
            assert new[key][k] == v[k], (key, k)
for f in ["boundary.json", "rejects.json"]:
    assert load("n10/" + f) == read(prior / f)
print(
    "PASS 51 host + 51 Miri, 14 matched triples, 8 compile rejections, pruning, N10 replay",
    budget,
    flush=True,
)
if sys.argv[1:] in (["--new"], ["--record-new"]):
    sys.exit(0)
paths = load("paths.json")
assert set(paths) == {
    a + "/" + k for a in ["arm", "ia32"] for k in ["buddy_heap", "retain"]
}
for k, v in paths.items():
    assert (
        v["same_sources"]
        and v["controlled"] == v["baseline"] == read(prior / "n4.json")["native/" + k]
    )
    assert v["random_path"]["trace"] == v["controlled"]["trace"]
    assert v["fixed_sha"] == v["controlled"]["sha256"]
r = out / "regression"
assert len(load("regression/exits.json")) == 38 and not any(
    load("regression/exits.json").values()
)
for f, h in load("regression/compatibility.json").items():
    assert digest(P(f)) == h, f
for group in ["n6", "n7"]:
    for f, h in read(r / group / "sha256.json").items():
        assert digest(r / group / f) == h
for name in [
    "n6/sizes.csv",
    "n6/units.csv",
    "n6/regression.csv",
    "n7/sizes.csv",
    "n7/coverage.csv",
]:

    def stable(p):
        return [
            {k: v for k, v in row.items() if k not in ["sha256", "digest"]}
            for row in rows(p)
        ]

    assert stable(prior / name) == stable(r / name), name


def miri(d):
    result = []
    for f in ["n6/host.json", "n6/checks.json", "n7/checks.json"]:
        for suite, lines in read(d / f).items():
            if suite == "n5host.log" or (f != "n6/host.json" and "miri" not in suite):
                continue
            result.extend(
                (suite, l[5:].split(" ...")[0])
                for l in lines
                if l.startswith("test ")
                and (l.endswith(" ... ok") or " ... depth=" in l)
            )
    return sorted(result)


assert len(miri(r)) == 68 and miri(prior) == miri(r)
assert (r / "n6/observed.tsv").read_text() == P(
    "host/contract-check/evidence.tsv"
).read_text()
assert (
    len(read(r / "n6/prior.json")) == 188 and len(read(r / "n6/previous5.json")) == 112
)
assert len(read(r / "n7/images.json")) == 26
for k, v in read(r / "n7/images.json").items():
    assert v["sizes"] == read(prior / "n7/images.json")[k]["sizes"]
assert [(v["case"], v["exit"]) for v in read(r / "n9-cases.json")] == [
    (v["case"], v["exit"]) for v in read(prior / "n9-cases.json")
]
assert len(read(r / "n9-boots.json")) == 4
check(
    "manifest.json",
    {
        p.relative_to(out).as_posix(): sha(p)
        for p in out.rglob("*")
        if p.is_file() and p != out / "manifest.json"
    },
)
print(
    "PASS compatibility: 59 commands, 68 Miri, N3-N9,",
    len(load("manifest.json")),
    "archived files",
)
