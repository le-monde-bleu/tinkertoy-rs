"""Bind the experiment to the tested sources and an independently evaluated Rust graph."""

import experiment28 as r
import subprocess as sp, hashlib, json
from pathlib import Path as P


def reg():
    return (
        " ".join(sorted(r.known))
        + "\n"
        + "".join(f"{k} {v}\n" for k, v in sorted(r.deps.items()))
    )


def scope():
    versions = sp.check_output(["rustc", "-Vv"], text=True)
    listing = ["Cargo.toml", "host/contract-check/src/graph.rs", "tools/n28/graph.rs"]
    for path in [
        "src",
        "apps/pipeline",
        "tools/n28/lab",
        "tools/resource-lab/src",
        "components/fifo",
        "components/control",
        "components/pool",
        "components/scan",
        "components/fixed",
        "components/table",
    ]:
        listing.extend(
            p.as_posix()
            for p in P(path).rglob("*")
            if p.is_file()
            and p.suffix in (".rs", ".toml", ".lock")
            and "target" not in p.parts
        )
    return dict(
        rust=versions,
        registry=reg(),
        overlays={
            name: [file, [list(e) for e in edits], sorted(changes)]
            for name, file, edits, changes, *_ in r.cases()
        },
        sources={
            s: hashlib.sha256(P(s).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for s in sorted(listing)
        },
    )


def approved(receipt, current, delta):
    if (
        receipt["inputs"] != current
        or not delta
        or not delta <= r.known
        or set(receipt["edges"]) != set(r.deps)
    ):
        return sorted(r.deps)
    if any(
        sorted(u for u, v in receipt["edges"].items() if k in v)
        != r.select({k}, r.deps)
        for k in r.known
    ):
        return sorted(r.deps)
    return sorted(u for u, v in receipt["edges"].items() if set(v) & delta)


def audit(data):
    current = scope()
    assert current == data["inputs"]
    for name, file, edits, changes, hand, path, detector in r.cases():
        assert approved(data, current, changes) == hand
    for k in ("rust", "registry", "sources", "overlays"):
        assert approved(data, dict(current, **{k: None}), {"queue"}) == sorted(r.deps)
    assert approved(
        dict(data, edges=dict(data["edges"], inbox=["pool"])), current, {"queue"}
    ) == sorted(r.deps)
    assert approved(data, current, {"unknown"}) == sorted(r.deps)


if __name__ == "__main__":
    exe = P("target/n28/edges.exe")
    exe.parent.mkdir(parents=True, exist_ok=True)
    sp.run(["rustc", "--edition=2021", "tools/n28/graph.rs", "-o", exe], check=True)
    graph = sp.check_output([exe], input=reg(), text=True)
    receipt = dict(
        inputs=scope(),
        edges={k: v for k, *v in (x.split() for x in graph.splitlines())},
    )
    audit(receipt)
    r.record("registry.json", receipt)
