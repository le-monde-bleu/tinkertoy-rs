"""Independent offline recomputation. No rebuild or use as a release gate."""

from check import base, read, save, out, g, manual, select, hashlib, json

if not __debug__:
    raise RuntimeError
ref = json.loads(read(out / "reference.json"))
for name, h in ref["hashes"].items():
    p = base / name if name.endswith(".json") else base / "client" / name
    assert hashlib.sha256(read(p).encode()).hexdigest() == h
rows = json.loads(read(out / "runs.json"))
universe = set(ref["tests"])
binding = read(base / "client/binding.rs")
assert len(rows) == 2 * len(manual)
for name in manual:
    assert {v["fault"] for v in rows if v["binding"] == name} == {True, False}


def pick(key):
    old, new, _ = g["bindings"][key]
    return select(
        binding, binding.replace('"' + old + '.rs"', '"' + new + '.rs"'), universe
    )


for row in rows:
    key = row["binding"]
    tests, facts, inv, all_tests = pick(key)
    assert not all_tests and (tests, facts, inv) == (
        row["dependency"],
        row["facts"],
        row["invariants"],
    )
    gold = set(manual[key].split())
    failures = set(row["failed"])
    assert bool(failures) == row["fault"] and failures <= gold <= set(tests)
    assert sorted(set(tests) - gold) == row["extra"]
# Negative control: removing just one test edge leaves pressure registered
# elsewhere. The graph still resolves, but misses a known failing test.
edge = g["obligations"]["S3.commit"]
idx = edge.index("pressure")
edge.pop(idx)
try:
    selected, *_ = pick("consumer")
    witness = next(x for x in rows if x["binding"] == "consumer" and x["fault"])
    lost = sorted(set(witness["failed"]) - set(selected))
    assert lost == ["pressure"]
finally:
    edge.insert(idx, "pressure")
assert set(witness["failed"]) <= set(pick("consumer")[0])
removed = g["facts"].pop("acceptance")
try:
    assert pick("consumer")[3]
finally:
    g["facts"]["acceptance"] = removed
normal = [x for x in rows if not x["fault"]]
timed = [x for x in normal if "selected_ms" in x]


def total(k):
    return round(sum(x[k] for x in timed), 3)


save(
    "summary.json",
    dict(
        full=len(universe) * len(normal),
        manual=sum(len(x["manual"]) for x in normal),
        dependency=sum(len(x["dependency"]) for x in normal),
        extra=sum(len(x["extra"]) for x in normal),
        missed=sum(len(set(x["failed"]) - set(x["dependency"])) for x in rows),
        ledger_edges=sum(len(v[2]) for v in g["bindings"].values())
        + sum(map(len, g["facts"].values()))
        + sum(map(len, g["obligations"].values())),
        failed_pairs=sum(len(x["failed"]) for x in rows),
        mutation_kills=sum(bool(x["failed"]) for x in rows),
        removed_edge_misses=lost,
        unknown_fact_full=True,
        representative=[x["binding"] for x in timed],
        build_ms=total("build_ms"),
        full_ms=total("full_ms"),
        selected_ms=total("selected_ms"),
    ),
)
