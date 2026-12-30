"""Recompute the P20 gates from saved receipts, without building a product."""

from pathlib import Path as P
import json, re, subprocess as sp, hashlib

if not __debug__:
    raise RuntimeError("requires assertions")
out = P("experiments/p20/results")


def read(name):
    return json.loads((out / (name + ".json")).read_bytes())


def tests(name):
    s = (out / (name + ".txt")).read_text(encoding="utf8")
    ids = sorted(re.findall(r"^test (\S+) \.\.\.", s, re.M))
    assert "FAILED" not in s and len(ids) == sum(
        map(int, re.findall(r"ok\. (\d+) passed;", s))
    )
    return ids


src = read("source")
pin = src["commit"]
assert (
    hashlib.sha256(sp.check_output(["git", "archive", pin, *src["paths"]])).hexdigest()
    == src["archive"]
)
sp.run(
    ["git", "diff", "--quiet", "efb456cb", pin, "--", "foundation", "composition"],
    check=True,
)
sp.run(
    [
        "git",
        "diff",
        "--quiet",
        pin,
        "--",
        "foundation",
        "modules",
        "apps",
        "composition",
        "systems",
        "Cargo.lock",
        "Cargo.toml",
        "experiments/p19",
    ],
    check=True,
)
host = tests("host")
miri = tests("miri")
assert len(host) == 71 and host == sorted(miri + ["bounded_full"])
trace = (out / "host.txt").read_text()
edges = re.findall(r"accepted=(\d+) rejected=(\d+) mismatches=0", trace)
assert len(edges) == 2 and sum(int(x) + int(y) for x, y in edges) == 78429
rights = read("rights")
assert len(rights) == 49 and sum(k == "pass" for _, k, _ in rights) == 8
constraints = read("constraints")
assert sorted(
    (len(v), list(v.values()).count("compiled")) for v in constraints.values()
) == [(6, 2), (24, 5)]
assert len(read("p8")["rejected"]) == 4
for i, n in [(4, 3), (5, 5), (6, 3), (7, 4)]:
    entry = json.loads((out / f"p{i}.txt").read_bytes())
    assert len(entry["negative" if i != 7 else "rejections"]) == n


def historical(name):
    return json.loads((P("experiments/p19/results") / (name + ".json")).read_bytes())


for row in read("lengths"):
    role = row["role"]
    source = (
        "gateway"
        if role == "gateway"
        else ("water" if role in ("actuator", "monitor") else "work")
    )
    ref = next(
        x
        for x in historical(source)
        if (x["role"], x["target"]) == (role, row["target"])
        and x.get("recipe", "safe") == "safe"
    )
    assert all(row[k] == ref[k] for k in ("sections", "file", "memory"))
for row, ref in zip(read("paired"), historical("sampler"), strict=True):
    assert all(
        row[k] == ref[k]
        for k in ("target", "recipe", "output", "file", "sections", "memory")
    )
    if row["target"].startswith("thumb"):
        assert row["sha256"] == ref["sha256"]
for row in read("boards")["apps"]:
    if row["role"] == "gateway" and not row["pool"]:
        continue
    refs = (
        historical("work")
        + historical("water")
        + [x for x in historical("gateway") if x["recipe"] == "safe"]
        + [
            dict(x, role="sampler")
            for x in historical("sampler")
            if x["recipe"] == "Auto"
        ]
    )
    ref = next(
        x for x in refs if (row["target"], row["role"]) == (x["target"], x["role"])
    )
    assert all(
        row[k] == ref[k] for k in ("output", "tx", "normalized", "stacks") if k in ref
    )
    if row["target"].startswith("thumb"):
        assert row["sha256"] == ref["sha256"]

machine = read("machine")
assert machine["p2"]["edges"]["tt-startup"] == []
apps = read("boards")["apps"]
paired = read("paired")
assert len(paired) == 10 and all(x["delta"] == 0 for x in paired)
for target in constraints:
    arm = target.startswith("thumb")

    def select(rows):
        return [x for x in rows if x["target"] == target]

    rows = select(apps)
    assert (
        sorted(x["role"] for x in rows)
        == "actuator edge gateway gateway lifecycle monitor pipeline sampler thermal".split()
    )
    for x in rows:
        role = x["role"]
        slots = sorted(x["pool"].values())
        if role == "gateway":
            continue
        assert slots == ([16] if role in ("sampler", "edge") else [])
    gateways = [x for x in rows if x["role"] == "gateway"]
    assert [list(x["pool"].values()) for x in gateways] == [[], [108]]
    assert gateways[0]["normalized"] == gateways[1]["normalized"]
    if arm:
        assert sum(x["same_elf"] for x in rows) == 8 and gateways[1]["same_elf"]
    else:
        assert len(select(read("lengths"))) == 7
    assert [
        len(select(x))
        for x in [
            machine["p2"]["results"],
            machine["p7"],
            machine["p8"],
            machine["p14"],
            machine["p17"],
            read("off"),
        ]
    ] == [2, 2, 2, 1, 2, 1]
    assert all(
        x["output"] == "AIR OK\n" for x in select(read("field") + read("routes"))
    )
    assert len(select(read("field") + read("routes"))) == 10
    full, auto, manual, central, local = select(paired)
    assert auto["load"] == manual["load"] and [
        list(x["pool"].values()) for x in select(paired)
    ] == [[20], [16], [16], [20], [20]]
    if arm:
        assert all(x["same_elf"] for x in select(paired))
    else:
        assert [x["counter"] for x in select(paired)] == [3056, 3080, 3080, 3193, 2612]
rep = read("replacement")
assert [
    rep[k]
    for k in (
        "full",
        "dependency",
        "manual",
        "mutation_kills",
        "failed_pairs",
        "missed",
    )
] == [50, 30, 29, 5, 18, 0]
assert rep["removed_edge_misses"] == ["pressure"]
print(
    "PASS",
    len(host),
    "host",
    len(miri),
    "Miri, 78429 model edges, 2 targets, 20 external runs, 5 replacements",
)
