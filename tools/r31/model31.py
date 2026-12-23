"""Acyclic evidence dependencies for the frozen R31 replacement domain."""

import csv, hashlib, json
from pathlib import Path

rows = list(csv.DictReader(Path("tools/r31/contracts.csv").open(encoding="utf8")))
UNITS = {
    "fifo": "fifo",
    "pool": "pool",
    "protocol": "ready",
    "exhaustion": "give",
    "handoff": "commit",
}
NODES = {r["id"]: r["depends"].split() for r in rows}
assert len(NODES) == len(rows) and all(all(r.values()) for r in rows)
# Even cancel-only traces instantiate the concrete queue, so invalidate on
# binary specialization change regardless of whether a notice is sent.
NODES["exhaustion_test"] = ["give", "queue"]
UNITS["exhaustion"] = "exhaustion_test"
BASE = {"queue": "Ring", "storage": "Slots", "control": "P", "app": "Edge"}


def dependencies(node, path=()):
    if node in path:
        raise ValueError("cycle: " + node)
    if node in BASE:
        return {node}
    if node not in NODES:
        raise ValueError("unbound input: " + node)
    return set().union(*(dependencies(child, path + (node,)) for child in NODES[node]))


DEPS = {k: sorted(dependencies(v)) for k, v in UNITS.items()}
assert dependencies("ack") == set(BASE)
ALL = list(UNITS)
# Independently enumerated by reading the five unit bodies, not DEPS.
MANUAL = {
    "10": ["fifo", "protocol", "exhaustion", "handoff"],
    "01": ["pool", "handoff"],
    "11": ALL,
}


def select(old, new):
    if (
        set(old) != set(BASE)
        or set(new) != set(BASE)
        or any(not x for x in [*old.values(), *new.values()])
    ):
        return ALL
    for d in (old, new):
        if d not in [inputs(c, k) for c in "QTEP" for k in ("00", "01", "10", "11")]:
            return ALL
    changed = {k for k in BASE if old[k] != new[k]}
    if "app" in changed:
        return ALL
    return [u for u in ALL if changed.intersection(DEPS[u])]


def inputs(case, key):
    return dict(
        BASE,
        control=case,
        queue=["Ring", "Shift"][int(key[0])],
        storage=["Slots", "Bitmap"][int(key[1])],
    )
