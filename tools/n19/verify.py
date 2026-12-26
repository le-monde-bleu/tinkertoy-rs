"""Replay N19 artifacts and compare each observation with the paired N18 row."""

import gzip, json, re, sys, zipfile, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["tools/n18", "tools"]
from n18 import verify as legacy
from source import live
import ablate

assert __debug__
old = legacy.previous
root = P("results/open-assembly")
before, out = root / "n18", root / "n19"
legacy.out = old.out = out
sha, load, emit = old.sha, old.load, old.emit
baseline = ablate.base


def factors():
    r = out / "factors"
    rows = {}
    layout = load(r / "layout.json")
    for tag, lib, entry in ablate.sources():
        source = [sha(t.encode()) for t in (lib, entry)]
        if tag in ("00", "11"):
            t = layout[tag]
            assert t["sources"] == source
            (table,) = t["tables"].values()
            pattern = table["initializer"].split("constant <{")[1].split("}>")[0]
            assert (
                sum(map(int, re.findall(r"\[(\d+) x i8\]", pattern)))
                == table["bytes"]
                == {"00": 224, "11": 40}[tag]
            )
            assert table["uses"]
        for a in ("arm", "ia32"):
            for case in ("pair", "default", "eight"):
                k = a + "-" + case
                v = load(r / tag / (k + ".json"))
                ref = load(before / (k + ".json"))
                assert v["sources"] == source and v["exit"] == 0
                assert v["serial"] == ref["serial"] and v["stack"] == ref["stack"]
                (func,) = [
                    size
                    for s, size in v["symbols"].items()
                    if "State11route_value" in s
                ]
                size = sum(
                    v["sections"].get(s, 0)
                    for s in (".text", ".data", ".vectors", ".rodata")
                )
                cell = dict(file=size, route=func)
                if a == "arm":
                    raw = gzip.decompress((r / tag / (k + ".gz")).read_bytes())
                    assert v["meta"]["sha256"] == v["sha"]
                    assert legacy.obs.ar.replay(v["meta"], raw) == v["active"]
                    assert (
                        legacy.obs.sequence(v["meta"], raw)
                        == v["sequence"]
                        == ref["sequence"]
                    )
                    cell["joint"] = v["active"]["joint"]
                else:
                    assert sum(s[1] for s in v["loads"]) == size
                rows.setdefault(k, {})[tag] = cell
    for k, row in rows.items():
        a, b, c, d = (row[x]["file"] for x in ["00", "01", "10", "11"])
        row["saving"] = dict(
            table=a - c, ready=a - b, interaction=b + c - a - d, total=a - d
        )
        assert d < a
    emit("attribution.json", rows)
    print("PASS 24 paired factor builds and LLVM layout")


def pilot():
    # Reconstruct the intermediate implementation, not a runtime switch.
    lib = ablate.lib
    orig = sp.check_output(["git", "show", baseline + ":" + lib.as_posix()]).decode()
    new = lib.read_text()
    body = (
        new[: new.index("const fn singleton")]
        + orig[orig.index("impl Callers") : orig.index("    const fn check(self, n:")]
        + new[new.index("    const fn check(self, n:") :]
    )
    body = body.replace(
        "    #[inline(always)]\n    const fn has", "    const fn has"
    ).replace(".permits::<S>(", ".permits(")
    p = out / "pilot"
    symbols = load(p / "symbols.json")
    assert sha(body.encode()) == symbols.pop("lib_sha256")
    assert len(symbols) == 9 and list(symbols["arm-nine"].values()) == [34]
    rows = {}
    for k in symbols:
        sizes = []
        ref = load(before / (k + ".json"))
        for folder in [before, p, out]:
            v = load(folder / (k + ".json"))
            assert (
                v["exit"] == 0
                and v["stack"] == ref["stack"]
                and v["serial"] == ref["serial"]
            )
            if k.startswith("arm"):
                raw = gzip.decompress((folder / (k + ".gz")).read_bytes())
                assert legacy.obs.ar.replay(v["meta"], raw) == v["active"]
                assert legacy.obs.sequence(v["meta"], raw) == ref["sequence"]
            sizes.append(
                sum(
                    v["sections"].get(x, 0)
                    for x in [".text", ".rodata", ".vectors", ".data"]
                )
            )
        rows[k] = dict(zip(["baseline", "pilot", "final"], sizes))
    emit("pilot-summary.json", rows)


def scope():
    now = legacy.scope()
    prev = load(before / "scope.json")
    assert now["inputs"].keys() == prev["inputs"].keys()
    actual = {k for k in now["inputs"] if now["inputs"][k] != prev["inputs"][k]}
    assert actual == {"components/dispatch/entry.rs", "components/dispatch/src/lib.rs"}

    def measure(data):
        text = re.sub(r'"[^"]*"|//[^\n]*', "", "\n".join(live(data)))
        return {
            k: len(re.findall(v, text))
            for k, v in dict(
                conditions=r"\bif\b",
                matches=r"\bmatch\b",
                loops=r"\b(?:while|loop)\b",
                short_circuit=r"&&|\|\|",
                public_const=r"\bpub const fn\b",
            ).items()
        }

    delta, syntax = {}, {}
    for f in sorted(actual):
        orig = sp.check_output(["git", "show", baseline + ":" + f]).replace(
            b"\r\n", b"\n"
        )
        assert sha(orig) == prev["inputs"][f]
        data = P(f).read_bytes()
        old_m = legacy.metrics(orig)
        delta[f] = {k: v - old_m[k] for k, v in legacy.metrics(data).items()}
        syntax[f] = dict(before=measure(orig), after=measure(data))
    now.update(
        syntax=syntax,
        baseline=prev["current"],
        delta=delta,
        examples={
            "examples/n19/routes.rs": legacy.metrics(
                P("examples/n19/routes.rs").read_bytes()
            )
        },
    )
    assert (
        sum(v["lines"] for v in delta.values())
        == now["current"]["lines"] - prev["current"]["lines"]
    )
    emit("scope.json", now)
    print("PASS scope", now["current"])


def stations():
    # Reuse N18's actual serial/stack replay; replace only the derived comparator.
    report = {}
    legacy.emit = lambda name, v: report.update({name: v})
    legacy.stations()
    sizes = report["station-sizes.json"]
    symbols = load(out / "symbols.json")
    assert symbols.keys() == sizes.keys()
    for k, row in symbols.items():
        assert row["sha"] == sizes[k]["elf"] and row["names"]
        assert not any(
            re.search(r"__(?:rust|rg|rdl)_(?:alloc|realloc|dealloc)", name)
            for name in row["names"]
        ), k
        assert not any("Ready" in name and "3has" in name for name in row["names"]), k
    ref = load(before / "station-sizes.json")
    assert sizes.keys() == ref.keys()
    diffs = {}
    for k, row in sizes.items():
        current, prior = [load(p / (k + ".json")) for p in (out, before)]
        assert (
            current["serial"] == prior["serial"] and current["stack"] == prior["stack"]
        )
        fields = (
            ["section_bytes", "static", "arena", "msp", "joint"]
            if k.startswith("arm-")
            else ["section_bytes", "loaded"]
        )
        diffs[k] = legacy.compare([ref[k][i] for i in fields], [row[i] for i in fields])
    emit("station-sizes.json", sizes)
    emit("station-comparison.json", diffs)


def paired(name, rows):
    assert name == "comparison.json"
    ref = load(before / name)
    assert ref.keys() == rows.keys() and len(rows) == 454
    emit(
        name, {k: legacy.compare(ref[k]["after"], v["after"]) for k, v in rows.items()}
    )


def verify():
    scope()
    factors()
    if "--factors" in sys.argv:
        return
    stations()
    pilot()
    assert load(out / "limits.json") == load(before / "limits.json")
    old.proofs()
    jobs = load(out / "jobs.json")
    assert len(jobs) == 46 and all(x["exit"] == 0 for x in jobs.values())
    assert len(jobs["ready"]["passed"]) >= 2 and len(jobs["checker"]["passed"]) >= 19
    tests = load(out / "tests.json")
    assert len(tests) == 22 and all(len(set(x)) == 4 for x in tests.values())
    for k in [*legacy.cases.cases, "capacity", "routes"]:
        assert sorted(tests["miri/" + k]) == sorted(tests["host/" + k])
    old.emit = paired
    with zipfile.ZipFile(out / "regression.zip") as z:
        assert len(z.namelist()) == 568 and z.testzip() is None
        old.verify_archive(z)
        repeats = load(out / "repeats/records.json")
        assert len(repeats) == 12
        with zipfile.ZipFile(before / "regression.zip") as original:
            for tag, archive in [("n18", original), ("n19", z)]:
                images = json.loads(archive.read("n14-replay/arm-fixed-images.json"))
                for mode in ["stats", "extra"]:
                    for i in range(3):
                        key = f"{tag}-{mode}-{i}"
                        v = repeats[key]
                        assert v["sha"] == v["meta"]["sha256"] == images[mode]["sha"]
                        assert v["history"] == images[mode]["history"]
                        raw = gzip.decompress(
                            (out / "repeats" / ("n12-arm-" + key + ".gz")).read_bytes()
                        )
                        assert legacy.obs.ar.replay(v["meta"], raw) == v["active"]
        for name in ("control-thermal", "thermal-0"):
            first = load(out / ("first-" + name + ".json"))
            repeat = json.loads(z.read("n15/activity/" + name + ".json"))
            raw = gzip.decompress((out / ("first-" + name + ".gz")).read_bytes())
            assert first["meta"]["sha256"] == repeat["meta"]["sha256"]
            assert (
                legacy.obs.ar.replay(first["meta"], raw)
                == first["active"]
                == repeat["active"]
            )
        assert (
            z.read("n14/legacy/observed.tsv")
            == (out / "review/candidate.tsv").read_bytes()
        )
        pins = P("host/contract-check/evidence.tsv").read_text().splitlines()
        fresh = (out / "review/candidate.tsv").read_text().splitlines()
        assert len(fresh) == len(pins) == 9 and fresh[0] == pins[0]
        audit = load(out / "review/sections.json")
        for new, pin in zip(fresh[1:], pins[1:], strict=True):
            target, key, digest, record = new.split()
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
