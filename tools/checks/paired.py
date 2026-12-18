"""Median per stage, median within-pair change and its observed range."""

import json, csv, statistics, sys
from cost import OUT, REVS


def compare(rows, roles, n, metrics):
    for role, other in roles.items():
        data = [r for r in rows if r["role"] == role]
        assert len(data) == (n + 1) * (2 + bool(other))
        for tag in ["R0"] + ([other] if other else []):
            for k, unit in metrics.items():

                def values(s):
                    a = {
                        int(r["pair"]): float(r[k]) / float(r.get("n", unit))
                        for r in data
                        if r["stage"] == s
                    }
                    assert sorted(a) == list(range(n + 1))
                    return [a[i] for i in range(1, n + 1)]

                a, b = values(tag), values("R9")
                d = [100 * (y / x - 1) for x, y in zip(a, b)]
                print(
                    role,
                    tag,
                    "to R9",
                    k,
                    *[
                        round(v, 3)
                        for v in (
                            statistics.median(a),
                            statistics.median(b),
                            statistics.median(d),
                            min(d),
                            max(d),
                        )
                    ],
                    sum(v > 0 for v in d)
                )


if __name__ == "__main__":
    result = json.loads((OUT / "build.json").read_text())
    assert result["revs"] == REVS
    compare(
        result["rows"],
        dict(gateway=None, lifecycle=None),
        6,
        dict(wall_ms=1, rustc_peak=1048576),
    )
    if "--build-only" not in sys.argv:
        with (OUT / "host.csv").open() as f:
            rows = list(csv.DictReader(f))
        for role in ["queue", "gateway"]:
            assert len(set(x["checksum"] for x in rows if x["role"] == role)) == 1
        compare(rows, dict(gateway="utf8", queue="bounds"), 12, dict(cycles=1, ns=1))
