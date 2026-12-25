"""Use Rust keys and selection, independent R35 controls and manual columns."""

from pathlib import Path as P
import subprocess as sp, sys, csv, hashlib, json

sys.path[:0] = ["tools/r35"]
import bench35 as b
from observe import binary, out, sha


def encode(d):
    return ",".join(k + "=" + v for k, v in sorted(d.items()))


def plan(a, z, keys):
    return list(
        csv.reader(
            sp.check_output(
                [binary, "impact", encode(a), encode(z), scope, encode(keys)], text=True
            ).splitlines()
        )
    )


def keys(a):
    return {u: k for u, _, _, k in plan(a, a, {})}


def save(name, header, rows):
    with (out / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


if __name__ == "__main__":
    assert __debug__
    scope = b.pack(
        [
            b.design(),
            sha(binary),
            {p.name: sha(p) for p in b.BIN.glob("*.exe")},
            sp.check_output(["rustc", "-Vv"], text=True),
        ]
    )
    labels = []
    for r in b.cases:
        a, z = b.pair("P", r)
        for u, deps, reason, _ in plan(a, z, keys(a)):
            labels.append(
                [
                    r["case"],
                    u,
                    deps,
                    reason,
                    int(reason != "reuse"),
                    int(u in b.manual(r)),
                ]
            )
    save("invalidations.csv", "case unit dependencies reason contract manual", labels)
    assert (out / "invalidations.csv").read_text() == P(
        "results/paper/r35/invalidation.csv"
    ).read_text()
    print("126 matches", flush=True)
    trials = []
    for control in "QTEP":
        for r in b.cases:
            if r["case"] not in b.changes:
                continue
            a, z = b.pair(control, r)
            for u in b.host:
                assert b.run(control, "", a, u)[0] == "ok"
            work = [
                u
                for u, _, why, _ in plan(a, z, keys(a))
                if why != "reuse" and u in b.host
            ]
            assert work == b.manual(r)
            for mode, units in [
                ("full", b.host),
                ("manual", b.manual(r)),
                ("auto", work),
            ]:
                for u in units:
                    status, _ = b.run(control, "", z, u)
                    assert status == "ok"
                    trials.append([control, r["case"], mode, u, b.count(z, u), status])
            print(control, r["case"], work, flush=True)
    save("units.csv", "control change mode unit cases status", trials)
    cases = []
    for bug in ["queue", "pool", "handoff", "commit", "channel"]:
        r = next(
            r
            for r in b.cases
            if r["case"] == "fault-" + ("pool" if bug == "handoff" else bug)
        )
        a, z = b.pair("P", r)
        prior = keys(a)
        for u in b.host:
            assert b.run("P", "", a, u)[0] == "ok"
        auto = [u for u, _, why, _ in plan(a, z, prior) if why != "reuse"]
        outcomes = {}
        for u in b.host:
            status, why = b.run("P", bug, z, u)
            outcomes[u] = status
            assert (b.run("P", bug, z, u)[0] if u in auto else "ok") == status
            cases.append([bug, u, int(u in auto), status, status, why])
        assert "failed" in outcomes.values()
        if bug == "handoff":
            # Remove only the storage input of the handoff receipt.
            weak = [
                u
                for u in auto
                if u != "handoff"
                or set(b.deps[u]) - {"storage"} & {k for k in a if a[k] != z[k]}
            ]
            assert (
                weak == ["pool"]
                and outcomes["pool"] == "ok"
                and outcomes["handoff"] == "failed"
            )
            recovered = [u for u, _, why, _ in plan(a, z, {}) if why != "reuse"]
            assert recovered == b.units and b.run("P", bug, z, "handoff")[0] == "failed"
            save(
                "omission.csv",
                "omitted weakened result restored detection",
                [
                    [
                        "storage->handoff",
                        "+".join(weak),
                        "miss",
                        "+".join(recovered),
                        "handoff",
                    ]
                ],
            )
    save("faults.csv", "bug unit selected full auto diagnostic", cases)
    print("pass", scope)
