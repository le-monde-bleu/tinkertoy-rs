"""Recompute N20 from raw evidence. No writes unless --record is specified."""

import sys, json, gzip, re, zipfile, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["tools/n19", "tools"]
from n19 import verify as previous
from source import live, metrics

assert __debug__
legacy, old = previous.legacy, previous.old
load, emit, sha = previous.load, previous.emit, previous.sha
baseline = "8facad23ac28fa5ece2712a185f614edd054432f"
before = previous.before = previous.root / "n19"
out = previous.out = legacy.out = old.out = previous.root / "n20"
new = {"assembly/arm.rs", "assembly/ia32.rs"}
changed = {
    "assembly/entry.rs",
    "assembly/port.rs",
    "assembly/src/lib.rs",
    "components/dispatch/entry.rs",
}


def source(p):
    return P(p).read_bytes().replace(b"\r\n", b"\n")


def frozen(p):
    return sp.check_output(["git", "show", baseline + ":" + p]).replace(b"\r\n", b"\n")


def code(data):
    return data.split(b"#[cfg(test)]\nmod tests {")[0]


def syntax(blobs):
    text = re.sub(
        r'"[^"]*"|//[^\n]*',
        "",
        "\n".join(l for data in blobs for l in live(code(data))),
    )
    return {
        k: len(re.findall(v, text))
        for k, v in dict(
            conditions=r"\bif\b",
            matches=r"\bmatch\b",
            loops=r"\b(?:while|loop)\b",
            short_circuit=r"&&|\|\|",
            functions=r"\bfn\s+\w+",
            unsafe_fns=r"\bunsafe(?: extern )?\s*fn\b",
        ).items()
    }


def scope():
    prior = load(before / "scope.json")
    assert json.loads(frozen((before / "scope.json").as_posix())) == prior
    inputs = {k: sha(source(k)) for k in set(prior["inputs"]) | new}
    assert {k for k, h in prior["inputs"].items() if inputs[k] != h} == changed
    delta = {}
    totals = prior["current"].copy()
    for f in sorted(changed | new):
        data = source(f)
        old_data = b"" if f in new else frozen(f)
        if f not in new:
            assert sha(old_data) == prior["inputs"][f]
        old_m = metrics(old_data)
        delta[f] = {k: v - old_m[k] for k, v in metrics(code(data)).items()}
        for k, v in delta[f].items():
            totals[k] += v
        totals["runtime"] += delta[f]["lines"]
    simple = source("assembly/entry.rs")
    router = source("components/dispatch/entry.rs")
    for data in (simple, router, source("examples/n20/src/main.rs")):
        assert b"#![forbid(unsafe_code)]" in data and b"tt_startup::install!" in data
    leaves = [
        "assembly/src/lib.rs",
        "assembly/port.rs",
        *sorted(new),
        "platforms/ia32/pc.rs",
    ]
    for p in leaves:
        text = code(source(p))
        assert not re.search(
            rb"\b(?:application|tinkertoy_rs|tt_dispatch|Selected|Router|Program)\b",
            re.sub(rb"//[^\n]*", b"", text),
        )
    assert all(b"#[path" not in data for data in (simple, router))
    syntax_delta = dict(
        before=syntax([frozen(f) for f in sorted(changed)]),
        after=syntax([source(f) for f in sorted(changed | new)]),
    )
    emit(
        "scope.json",
        dict(
            inputs=inputs,
            baseline=prior["current"],
            current=totals,
            prior_ceiling=10423,
            delta=delta,
            syntax=syntax_delta,
            foundation_rust={p: metrics(code(source(p))) for p in leaves},
            test_lines=metrics(source("assembly/src/lib.rs"))["lines"]
            - metrics(code(source("assembly/src/lib.rs")))["lines"],
            demo=metrics(source("examples/n20/src/main.rs")),
        ),
    )
    print("PASS scope", totals, syntax_delta)


def isolated():
    r = load(out / "isolation.json")
    assert r["graph"] == {"tt-startup": [], "isolated-image": ["tt-startup"]}
    assert r["host"] == r["miri"] == ["tests::checked_handoff", "tests::geometry"]
    assert len(r["inputs"]) == 11
    for p, h in r["inputs"].items():
        assert sha(source(p)) == h, p
    for a in ["arm", "ia32"]:
        x = r[a]
        assert x["switch"]["serial"] == "MW2W3." and x["local"]["serial"] == "M34."
        assert x["switch"]["sha"] != x["local"]["sha"] and x["bytes"] > 0
        for k in ("private", "raw", "unknown"):
            assert x[k]["exit"] == 101
    print("PASS independent builds, 4 policy boots, 6 compile refusals")


def verify():
    scope()
    if "--scope" in sys.argv:
        return
    isolated()
    legacy.cases.reject["bad-stack"] = "invalid stack geometry"
    previous.stations()
    kit = load(out / "kit.json")
    assert len(kit) == 57
    for path in changed | new:
        assert kit[path] == sha(source(path)), path
    r = load(out / "recheck.json")
    for tag, path in [("n19", before), ("n20", out)]:
        ref = load(path / "arm-pair.json")
        assert len(r[tag]) == 3
        for i, row in enumerate(r[tag]):
            raw = gzip.decompress((out / f"{tag}-repeat-{i}.gz").read_bytes())
            meta = row["meta"]
            assert meta["sha256"] == ref["sha"]
            assert legacy.obs.sequence(meta, raw) == ref["sequence"]
            assert legacy.obs.ar.replay(meta, raw) == row["active"] == ref["active"]
        matched = r["same_path"][tag]
        assert matched["serial"] == load(path / "ia32-single.json")["serial"]
        assert matched["sections"][".bss"] == 27808

    assert load(out / "limits.json") == load(before / "limits.json")
    old.proofs()
    jobs = load(out / "jobs.json")
    assert len(jobs) == 50 and all(x["exit"] == 0 for x in jobs.values())
    assert len(jobs["ready"]["passed"]) >= 2 and len(jobs["checker"]["passed"]) >= 19
    tests = load(out / "tests.json")
    assert len(tests) == 22 and all(len(set(x)) == 4 for x in tests.values())
    for k in [*legacy.cases.cases, "capacity", "routes"]:
        assert sorted(tests["miri/" + k]) == sorted(tests["host/" + k])
    old.emit = previous.paired
    with zipfile.ZipFile(out / "regression.zip") as z:
        assert len(z.namelist()) == 568 and z.testzip() is None
        old.verify_archive(z)
        for a in ["arm", "ia32"]:
            binding = load(out / ("bind20" + a + ".json"))
            assert (
                binding["clean"] == binding["restored"]
                and "ready=omit:reviewed" in binding["clean"]
            )
            assert (
                "ready=keep:unmatched" in binding["changed"]
                and binding["manual"]["exit"] == 101
            )
            assert (
                binding["clean"].split()[1]
                == load(out / "review" / (a + "-review.json"))["report"].split()[1]
            )
            inventory = json.loads(z.read("n14/" + a + "-inputs.json"))
            for path in changed | new:
                assert inventory[path] == sha(source(path)), path
            ref = load(out / "review" / (a + "-review.json"))
            prev = load(before / "review" / (a + "-review.json"))
            assert (
                ref["binding"] == prev["binding"] and ref["history"] == prev["history"]
            )
            assert ref["report"].split()[1] != prev["report"].split()[1]
        assert json.loads(z.read("n14-full/exhaustion.json"))["requests"] == 65535
        for name in ("control-thermal", "thermal-0"):
            first = load(out / ("first-" + name + ".json"))
            repeat = json.loads(z.read("n15/activity/" + name + ".json"))
            raw = gzip.decompress((out / ("first-" + name + ".gz")).read_bytes())
            assert first["meta"]["sha256"] == repeat["meta"]["sha256"]
            # Reproduce each capture exactly. Pacing the UART can change the
            # last save and RX exception count without changing any peak.
            other = gzip.decompress(z.read("n15/activity/" + name + ".gz"))
            left, right = first["active"], repeat["active"]
            assert legacy.obs.ar.replay(first["meta"], raw) == left
            assert legacy.obs.ar.replay(repeat["meta"], other) == right
            assert left.keys() == right.keys()
            for k in left:
                if k == "saves":
                    assert abs(left[k] - right[k]) <= 1
                elif k == "exception_entries":
                    assert left[k].keys() == right[k].keys()
                    for v in left[k]:
                        assert abs(left[k][v] - right[k][v]) <= int(v == "22")
                else:
                    assert left[k] == right[k], (name, k)
        assert (
            z.read("n14/legacy/observed.tsv")
            == (out / "review/candidate.tsv").read_bytes()
        )
        pins = P("host/contract-check/evidence.tsv").read_text().splitlines()
        fresh = (out / "review/candidate.tsv").read_text().splitlines()
        assert len(fresh) == len(pins) == 9 and fresh[0] == pins[0]
        audit = load(out / "review/sections.json")
        for observed, pin in zip(fresh[1:], pins[1:], strict=True):
            target, key, digest, record = observed.split()
            assert [target, key] == pin.split()[:2]
            arch = "arm" if target.startswith("thumb") else "ia32"
            stem = arch + "-" + key
            assert (
                audit[stem]["approved"] == pin.split()[2]
                and audit[stem]["candidate"] == digest
            )
            data = z.read("n14/legacy/" + stem + ".json")
            assert sha(data) == record and json.loads(data) == dict(
                load(out / "review" / (stem + ".json")), sha256=digest
            )
    emit(
        "manifest.json",
        dict(
            baseline=baseline,
            files={
                p.relative_to(out).as_posix(): sha(p.read_bytes())
                for p in out.rglob("*")
                if p.is_file() and p.name != "manifest.json"
            },
            trace_driver=sha(
                P("tools/n15/trace.py").read_bytes().replace(b"\r\n", b"\n")
            ),
            sources={
                p.as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n"))
                for d in (
                    "tools/n20",
                    "examples/n20",
                    "tools/n19",
                    "examples/n19",
                    "tools/n18",
                    "examples/n18",
                    "tools/n17",
                    "examples/n17",
                )
                for p in P(d).rglob("*")
                if p.is_file() and not {"target", "__pycache__"}.intersection(p.parts)
            },
        ),
    )
    print("PASS Miri, 454 regression and 29 station pairs, archive and source index")


if __name__ == "__main__":
    verify()
