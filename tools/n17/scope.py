"""Recompute N16 vs N17 on the same production files, separately from examples."""

import sys, hashlib, json, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "tools/n16")
from source import metrics

root = P("results/open-assembly")


def scope():
    old = json.loads((root / "n16/scope.json").read_bytes())["open"]
    totals = old["totals"].copy()
    delta = {}
    inputs = {}
    for f, row in old["files"].items():
        data = P(f).read_bytes().replace(b"\r\n", b"\n")
        inputs[f] = hashlib.sha256(data).hexdigest()
        stats = metrics(data)
        if row == stats:
            continue
        assert f.startswith(("assembly/", "components/dispatch/", "platforms/")), f
        delta[f] = {k: v - row[k] for k, v in stats.items()}
        for k, v in delta[f].items():
            totals[k] += v
        totals["runtime"] += delta[f]["lines"]
    for folder in (
        "assembly",
        "platforms",
        "components",
        "src",
        "systems",
        "host/contract-check",
    ):
        assert not sp.check_output(
            ["git", "ls-files", "--others", "--exclude-standard", folder], text=True
        ).strip(), folder
    assert totals["unsafe"] == 50 and totals["asm"] == 16
    return dict(
        baseline=old["totals"],
        current=totals,
        delta=delta,
        inputs=inputs,
        prior_ceiling=10423,
        examples={
            p.as_posix(): metrics(p.read_bytes())
            for p in P("examples/n17").rglob("*.rs")
            if "target" not in p.parts
        },
    )


if __name__ == "__main__":
    print(scope()["current"])
