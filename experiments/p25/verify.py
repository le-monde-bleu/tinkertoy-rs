"""Reconcile archived paired runs without invoking QEMU, v86 or rustc."""

import csv, re, json
from pathlib import Path as P

assert __debug__
out = P("experiments/p25/results")


def read(s):
    return json.loads((out / (s + ".json")).read_text())


def key(x):
    return x["target"], x["role"], x["mode"]


def size(x):
    return x.get("flash", x["file"])


def same(a, b):
    assert key(a) == key(b)
    for k in ("state", "stacks", "normalized", "tx", "rx", "fragments"):
        assert a.get(k) == b.get(k), k
    for k in (".data", ".bss"):
        assert a["sections"].get(k) == b["sections"].get(k)
    assert sorted(a["pool"].values()) == sorted(b["pool"].values())
    expected = (
        a.get("output", "")
        .replace("EDGE A0 STOP B4 RETRY", "EDGE STOP RETRY")
        .replace("EDGE 3 OFF FREE 2 ISOLATED 0", "EDGE 3 OFF\nEDGE FREE")
    )
    assert expected == b.get("output", "")


prior = {key(x): x for x in read("../../p24/results/after")}
regular = {key(x): x for x in read("release")}
extra = {key(x): x for x in read("acceptance")}
assert regular.keys() == prior.keys() and len(regular) == 20
assert len(extra) == 10
with (out / "resources.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("target role mode P24 P25 delta acceptance state stacks pool".split())
    for k, x in sorted(regular.items()):
        same(prior[k], x)
        if k[1] in ("edge", "sampler", "pipeline", "thermal", "lifecycle"):
            same(x, extra[k])
        else:
            assert size(prior[k]) == size(x)
        w.writerow(
            [
                *k,
                size(prior[k]),
                size(x),
                size(x) - size(prior[k]),
                size(extra[k]) if k in extra else "",
                x["state"],
                x["stacks"],
                sum(x["pool"].values()),
            ]
        )
assert len(read("gateway-boolean")) == 4
for x in read("gateway-boolean"):
    same(prior[key(x)], x)
    assert size(x) > size(prior[key(x)])
edges = read("edge")
assert len({(x["target"], x["version"], x["case"]) for x in edges}) == 22
with (out / "ablation.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["target", "version", "case", "image", "control_and_run_symbols"])
    for x in edges:
        base = prior[x["target"], "edge", "boot"]
        assert x["output"] == base["output"]
        assert x["state"] == base["state"] and x["stacks"] == base["stacks"]
        if x["case"] == "original" and x["version"] == "P24":
            assert size(x) == size(base)
        w.writerow(
            [
                x["target"],
                x["version"],
                x["case"],
                size(x),
                sum(
                    v
                    for k, v in x["symbols"].items()
                    if "control" in k or "demo_edge" in k
                ),
            ]
        )
for target in {k[0] for k in prior}:
    b = read("boundary")[target]
    assert len(b["images"]) == 10 and [k for k, v in b["expanded"].items() if v] == [
        "tt-startup"
    ]
    for k, image in b["images"].items():
        assert ("modules/src/services/requests.rs" in image["files"]) == (
            k in ("gateway", "word", "copy")
        )
        assert not any(
            "systems/mixed/" in s or "systems/smoke/" in s for s in image["files"]
        )
    assert len([x for x in read("swaps") if x["target"] == target]) == 7
assert len(read("host")) == 77
for name, n in [("controls", 14), ("isolated", 8), ("miri", 13)]:
    assert (
        sum(
            map(
                int,
                re.findall(
                    r"ok\. (\d+) passed; 0 failed", (out / (name + ".txt")).read_text()
                ),
            )
        )
        == n
    )
assert read("audit")["P25"]["sites"]["acceptance"] == 30
print("P25 verified")
