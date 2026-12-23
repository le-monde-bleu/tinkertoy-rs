"""Replay a previously missed dependency using a real pre-change receipt."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench35 as b
from model35 import cases, deps


def experiment(record=False):
    r = next(r for r in cases if r["case"] == "fault-pool")
    old, new = b.pair("P", r)
    scope = b.pack(b.design())
    before = [
        r
        for r in b.data("unit_runs.csv")
        if r["case"] == "P" and r["config"] == b.payload(old, []).strip()
    ]
    assert len(before) == 6
    original = {r["unit"]: r["receipt"] for r in before if r["result"] == "ok"}
    original["frame"] = b.key(old, "frame", scope)
    assert original == b.cache(old, scope)
    weak = {**deps, "handoff": deps["handoff"] - {"storage"}}
    scenarios = [
        ("incomplete", weak, b.cache_with(old, scope, weak), scope, ["pool"]),
        ("invalidate-all", weak, {}, scope, b.host),
        ("fixed", deps, original, scope, ["pool", "handoff"]),
        (
            "missing-fifo",
            deps,
            {u: k for u, k in original.items() if u != "fifo"},
            scope,
            ["fifo", "pool", "handoff"],
        ),
        ("different-scope", deps, original, "different", b.host),
    ]
    rows = []
    for name, edges, receipts, revision, expected in scenarios:
        selected = [
            u for u in b.plan(old, new, receipts, revision, edges) if u in b.host
        ]
        assert selected == expected
        for u in b.host:
            action = "run" if u in selected else "reuse"
            result = "failed" if u == "handoff" and action == "run" else "ok"
            if record and action == "run":
                actual, _ = b.run("P", "handoff", new, u)
                assert actual == result, (name, u, actual)
            rows.append([name, u, action, result])
    if record:
        b.write("recovery.csv", "scenario unit action observed", rows)
    actual = b.data("recovery.csv")
    assert [list(r.values()) for r in actual] == rows
    print("R35 omission, invalidation and recovery PASS")


if __name__ == "__main__":
    assert __debug__
    experiment("--record" in sys.argv)
