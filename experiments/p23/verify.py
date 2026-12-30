"""Offline verification of the archived records. No rebuild or source mutation."""

import csv, hashlib, json, re
from pathlib import Path as P
from collections import Counter

d = P(__file__).parent / "results"


def read(key):
    return json.loads((d / (key + ".json")).read_bytes())


def key(x):
    return x["target"], x["role"], x["mode"]


assert __debug__
cost = read("cost")
with (d / "lines.csv").open() as f:
    rows = list(csv.DictReader(f))
assert len({(x["version"], x["role"], x["file"], x["line"]) for x in rows}) == len(rows)
for phase in ["before", "after"]:
    counts = cost[phase]["independent"]
    lines = [x for x in rows if x["version"] == phase]
    for role, n in counts.items():
        assert n == sum(
            x["role"] == role
            or (
                role in ("batch", "word")
                and x["role"] == "gateway"
                and x["mode"] in ("common", role)
            )
            for x in lines
        )
    for pair, (shared, same, added, removed) in cost[phase]["edits"].items():
        a, b = pair.split("->")
        assert counts[a] - removed == counts[b] - added == shared + same
for f, digest in cost["after"]["inputs"].items():
    assert (
        hashlib.sha256(P(f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    ), f
baseline = {key(x): x for x in read("before")}
assert len(baseline) == 10 and {key(x) for x in read("after")} == set(baseline)
swaps = read("swaps")
assert Counter(x["change"] for x in swaps) == dict(
    sparse=4, ReadyQueue=2, WaitQueue=2, Scheduler=2
)
assert len({(key(x), x["change"]) for x in swaps}) == 10
for x in read("after") + swaps:
    b = baseline[key(x)]
    assert all(x[k] == b[k] for k in ("tx", "normalized", "fragments", "stacks"))
    assert sorted(x["pool"].values()) == ([108] if x["mode"] != "boot" else [])
for x in read("after"):
    b = baseline[key(x)]
    for k in (".data", ".bss"):
        assert x["sections"][k] == b["sections"][k]
    assert x["state"] == b["state"]
assert len(read("reject")) == 3
assert len(read("host")) == 77
assert len(re.findall(r"^test .* \.\.\. ok$", (d / "miri.txt").read_text(), re.M)) == 13
assert set(read("boundary")) == {k[0] for k in baseline}
for arch, v in read("boundary").items():
    assert {k for k, n in v["expanded"].items() if n} == {"tt-startup"}
    assert set(v["images"]) == {"monitor", "actuator", "gateway", "copy", "word"}
    for name, img in v["images"].items():
        assert ("modules/src/services/requests.rs" in img["files"]) == (
            name not in ("monitor", "actuator")
        )
        assert ("modules/src/services/pool.rs" in img["files"]) == (
            name in ("gateway", "copy")
        )
        assert img["tcb"] == sum(
            n for p, n in img["files"].items() if p.startswith("foundation/")
        )
print(
    "PASS: paired images, replacements, source totals, boundary, host and Miri records"
)
