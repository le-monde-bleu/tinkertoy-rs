"""Alternating UART round trips on immutable images, no rebuild."""

from replay import run, save, D, statistics, sys
import random, math

a = sys.argv[1]
rows = []


def pct(seq, p):
    return sorted(seq)[math.ceil(len(seq) * p) - 1]


def summary(seq):
    return [statistics.median(seq), pct(seq, 0.95)]


for i in range(31):
    rec = {"order": "AB" if i % 2 else "BA"}
    for s in rec["order"]:
        x = run(a, "edge", s, "paired")
        t = x["trace"]
        assert len(t) == 116
        rec[s] = [f["us"] for f in t]
        rec[s + "sha"] = x["sha256"]
    rows.append(rec)
    print(a, i, flush=True)
    save(D / f"paired-{a}.json", rows)
v = {s: [sum(row[s]) for row in rows[1:]] for s in "AB"}
d = [y - x for x, y in zip(v["A"], v["B"])]
rng = random.Random(8)
samples = [statistics.median(rng.choices(d, k=len(d))) for _ in range(10000)]
save(
    D / f"timing-{a}.json",
    dict(
        A=summary(v["A"]),
        B=summary(v["B"]),
        delta=summary(d),
        median_ci=[pct(samples, p) for p in (0.025, 0.975)],
    ),
)
