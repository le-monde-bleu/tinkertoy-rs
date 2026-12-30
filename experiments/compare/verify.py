"""Offline audit, from repository root. Python standard library only."""

import json, sys, statistics as st, gzip, hashlib
from pathlib import Path as P

sys.path.insert(0, "experiments/tools")
import active_report as ar

if not __debug__:
    raise SystemExit("assertions required")
out = P(sys.argv[1]) if len(sys.argv) > 1 else P(__file__).parent / "results"


def get(name):
    return json.loads((out / (name + ".json")).read_bytes())


def sha(p):
    return hashlib.sha256(P(p).read_bytes()).hexdigest()


p22 = get("inputs")["pin"] == "c6d4740ee700c551a6892dd57eb9578173db7bfc"
assert p22 or get("inputs")["pin"] == "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
roles = ["monitor", "actuator", "gateway"]
labels = ["cpp", "rust", "freertos", "zephyr"]


def key(label, role):
    return ("p9" if label == "rust" else label) + "-" + role


images = get("layout")
assert len(images) == (16 if p22 else 15)
cpp = get("cpp-build")
assert len(cpp) == 7
for k, v in cpp.items():
    if k == "compiler":
        continue
    role = k[:-4].split("-")[-1]
    assert (
        v["original"]
        == v["rebuilt"]
        == images[("cpp-" if "uart" in k else "original-") + role]["sha256"]
    )
if p22:
    from collections import Counter

    deployment = json.loads(P("experiments/p22/results/after.json").read_bytes())
    assert Counter(x["role"] for x in get("p9")["results"]) == Counter(
        {n: 2 for n in roles}
    )
    for rec in deployment:
        if rec["role"] not in roles or not rec["target"].startswith("thumb"):
            continue
        name = (
            ("word" if rec["role"] == "gateway" and not rec["pool"] else "p9")
            + "-"
            + rec["role"]
        )
        assert rec["sha256"] == images[name]["sha256"]
        assert rec["flash"] == images[name]["flash"]
        assert rec["sections"][".bss"] == images[name]["static"]
    raw = get("word")["results"]
    assert len(raw) == 2
    sample = next(x for x in raw if x["variant"] == "p9")
    assert sample["sha256"] == images["word-gateway"]["sha256"]
    assert all(
        x[field] == sample[field]
        for x in raw + get("p9")["results"]
        if x["role"] == "gateway"
        for field in ["tx", "fragments", "normalized"]
    )
    labels.append("word")
for row in (
    []
    if p22
    else json.loads(P("experiments/p1013/results/unified.json").read_bytes())["images"]
):
    if row["target"].startswith("thumb"):
        assert images["p9-" + row["role"]]["sha256"] == row["sha256"]
for role in roles:
    pair = [x for x in get("p9")["results"] if x["role"] == role]
    a, b = pair
    assert all(a[k] == b[k] for k in ["tx", "fragments", "normalized"])
    for x in pair:
        assert (
            x["sha256"]
            == images[key("rust" if x["variant"] == "p9" else "cpp", role)]["sha256"]
        )
    cost = get("cost")[role]
    for k in ("kernel", "cpp", "rust"):
        assert sum(cost[k].values()) == cost[k + "_total"]
for n, c, b, x, y, h in get("buddy")["rows"]:
    assert b == 2 ** (n - 3) and c == max(b, 4) and x == y == 8 + c and h == 16 * n
events = None
for label in labels:
    loop = get("loop-" + label)
    assert loop["qemu"] == get("rtt")["qemu"]
    e = loop["events"]
    assert len(e) == 62
    for i in range(2):
        e[i][2] = e[i][2][:8]
    if events is None:
        events = e
    assert events == e
    assert sum(row == ["from", "actuator", "5746070000000000"] for row in e) == 4
    assert sum(row == ["from", "actuator", "5746080000000000"] for row in e) == 3
    assert sum(row[:2] == ["from", "gateway"] and len(row[2]) == 108 for row in e) == 3
    for role in roles:
        if label == "word" and role != "gateway":
            assert loop["elf"][role] == images["p9-" + role]["sha256"]
            continue
        k = key(label, role)
        row = get(k)
        m = row["meta"]
        assert m["source"] == sha("experiments/tools/trace_sp.rs")
        assert loop["elf"][role] == m["sha256"] == images[k]["sha256"]
        assert (
            ar.replay(m, gzip.decompress((out / (k + ".gz")).read_bytes()))
            == row["active"]
        )
        s = images[k]["sections"]
        assert sum(n for _, a, n, t in s if t != "SHT_NOBITS") == images[k]["flash"]
        regions = list(m["stacks"].values())
        assert all(
            a + n <= b or b + l <= a
            for i, (a, n) in enumerate(regions)
            for b, l in regions[:i]
        )
        ram = sum(
            n
            for name, a, n, t in s
            if 0x20000000 <= a < 0x20010000 and name != ".stacks"
        )
        if label in ("freertos", "zephyr"):
            for name, (a, n) in m["stacks"].items():
                if label == "freertos" and name == "irq":
                    continue
                assert any(b <= a and a + n <= b + l for _, b, l, t in s)
                ram -= n
        assert ram == images[k]["static"]
        print(
            k,
            images[k]["flash"],
            ram,
            images[k]["budget"],
            *[row["active"][x] for x in ["kernel", "user", "total", "joint"]],
        )


def check(x):
    assert len(x) == 1000
    return dict(
        n=len(x),
        minimum=min(x),
        median=st.median(x),
        mean=st.mean(x),
        maximum=max(x),
        p95=sorted(x)[949],
        sd=st.stdev(x),
    )


for kind in ("rtt", "guest"):
    r = get(kind)
    assert (
        r["warm"] == 10
        and len(r["blocks"]) == 10 * len(labels)
        and r["qemu"] == get("rtt")["qemu"]
    )
    for label in labels:
        assert r["elf"][label] == images[key(label, "gateway")]["sha256"]
        rows = [v for v in r["blocks"] if v["system"] == label]
        assert [v["index"] for v in rows] == list(range(10)) and all(
            len(v["raw"]) == 100 for v in rows
        )
        x = [n for v in rows for n in v["raw"]]
        if kind == "rtt":
            assert check([n / 1e6 for n in x]) == r[label]
        else:
            assert sha("experiments/phase1/uart.rs") == r["source"]
            assert all(a < b < c < d for a, b, c, d in x)
            for col, values in zip(
                ["receive", "translate", "send", "first_to_last", "last_to_last"],
                zip(
                    *[
                        (b - a + 1, c - b, d - c, d - a + 1, d - b + 1)
                        for a, b, c, d in x
                    ]
                ),
            ):
                assert check(values) == r[label][col]
print(
    f"PASS: {len(images)} layouts, {len(images)-3} SP replays, {len(labels)} loops, {2000*len(labels)} samples, SLOC and Buddy"
)
