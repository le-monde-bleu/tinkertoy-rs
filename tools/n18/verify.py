"""N18 archive replay. Only --record writes tables. Run at the repository root."""

import sys, gzip, json, zipfile
from pathlib import Path as P
import station as cases

sys.path[:0] = ["tools", "tools/n17"]
from n17 import verify as previous
from n17.scope import scope, metrics

assert __debug__
root = P("results/open-assembly")
base, out = root / "n17", root / "n18"
previous.out = out
load, sha, emit = previous.load, previous.sha, previous.emit
obs = previous.obs


def compare(before, after):
    assert len(before) == len(after)
    return dict(
        before=before,
        after=after,
        delta=[b - a if a != "" and b != "" else None for a, b in zip(before, after)],
    )


def stations():
    rows = {}
    diffs = {}
    old = load(base / "station-sizes.json")
    errors = 0
    for a in ["arm", "ia32"]:
        configs = (
            cases.cases
            | {k: len(v) + 1 for k, v in cases.timed.items()}
            | {k: n for k, n in cases.wide.items() if a == "ia32" or n <= 10}
        )
        for case, n in configs.items():
            k = a + "-" + case
            v = load(out / (k + ".json"))
            assert v["exit"] == 0 and bytes.fromhex(v["serial"]) == cases.expected(
                n, case
            )
            if k in old:
                frozen = load(base / (k + ".json"))
                assert all(v[f] == frozen[f] for f in ("stack", "serial"))
            else:
                assert v["stack"] == [640] + [512] * (n - 1)
            s = v["sections"]
            file = sum(s.get(k, 0) for k in (".text", ".data", ".vectors", ".rodata"))
            payload = sum(v["stack"])
            row = dict(
                tasks=n,
                ready_bytes=(n + 7) // 8,
                section_bytes=file,
                payload=payload,
                elf=v["sha"],
            )
            if a == "arm":
                assert s[".stacks"] == payload + 16 * n
                meta = v["meta"]
                assert meta["sha256"] == v["sha"]
                raw = gzip.decompress((out / (k + ".gz")).read_bytes())
                assert len(raw) == 32 * meta["records"] + 8
                assert int.from_bytes(raw[-8:], "little") == meta["instructions"]
                activity = obs.ar.replay(meta, raw)
                assert activity == v["active"]
                causes = []
                seq = obs.sequence(meta, raw, causes)
                assert seq == v["sequence"]
                if case in cases.timed:
                    assert seq == [0] + [i for j in cases.timed[case] for i in (j, 0)]
                    assert causes == [15, 11] * (n - 1)
                else:
                    rounds = 2 if case in cases.wide else 32
                    assert seq == (
                        [0] + (cases.order(n, case) + [0]) * rounds if n > 1 else [0]
                    )
                    assert all(x == 11 for x in causes)
                assert all(
                    0 < activity["peaks"][str(i)] < size
                    for i, size in enumerate(v["stack"])
                )
                row.update(
                    static=s[".data"] + s[".bss"],
                    arena=s[".stacks"],
                    joint=activity["joint"],
                    msp=activity["kernel"],
                    transitions=len(seq) - 1,
                )
                fields = "section_bytes static arena msp joint".split()
            else:
                assert sum(x[1] for x in v["loads"]) == file
                loaded = sum(x[2] for x in v["loads"])
                assert loaded >= file + s[".bss"]
                row.update(loaded=loaded, padding=loaded - file - s[".bss"])
                fields = ["section_bytes", "loaded"]
            rows[k] = row
            if k in old:
                diffs[k] = compare(
                    [old[k][i] for i in fields], [row[i] for i in fields]
                )
        for case, reason in cases.reject.items():
            if a == "ia32" and case == "too-large":
                continue
            assert load(out / f"{a}-{case}.json") == dict(exit=101, reason=reason)
            errors += 1
    assert (len(rows), len(diffs), errors) == (29, 20, 19)
    emit("station-sizes.json", rows)
    emit("station-comparison.json", diffs)
    print(
        "PASS 29 images including IRQ at 9 tasks and IA-32 at 257, 19 refusals + two capacity checks"
    )


def sizes():
    old = load(base / "scope.json")
    new = scope()
    assert old["inputs"].keys() == new["inputs"].keys()
    changed = {p for p, k in new["inputs"].items() if old["inputs"][p] != k}
    assert changed == {
        "assembly/port.rs",
        "components/dispatch/entry.rs",
        "components/dispatch/src/lib.rs",
    }
    new["baseline"] = old["current"]
    new["delta"] = {
        p: {
            k: v - old["delta"].get(p, {}).get(k, 0) for k, v in new["delta"][p].items()
        }
        for p in changed
    }
    new["examples"] = {
        p.as_posix(): metrics(p.read_bytes())
        for p in P("examples/n18").rglob("*.rs")
        if "target" not in p.parts
    }
    assert (
        sum(d["lines"] for d in new["delta"].values())
        == new["current"]["lines"] - new["baseline"]["lines"]
    )
    # Count control-flow syntax separately. This does not claim cyclomatic complexity.
    import re, subprocess
    from source import live

    constructs = {}
    for f in sorted(changed):
        raw = subprocess.check_output(
            ["git", "show", "d741ac4c38c9008a0b5234d13f18c286c4611057:" + f]
        )
        assert sha(raw.replace(b"\r\n", b"\n")) == old["inputs"][f]

        def syntax(data):
            lines = "\n".join(live(data))
            lines = re.sub(r'"[^"]*"|//[^\n]*', "", lines)
            return {
                k: len(re.findall(v, lines))
                for k, v in dict(
                    conditions=r"\bif\b",
                    matches=r"\bmatch\b",
                    loops=r"\b(?:while|loop)\b",
                    short_circuit=r"&&|\|\|",
                    public_const=r"\bpub const fn\b",
                ).items()
            }

        constructs[f] = dict(before=syntax(raw), after=syntax(P(f).read_bytes()))
    new["syntax"] = constructs
    emit("scope.json", new)
    print("PASS scope", new["current"])


def compare_archive(name, rows):
    # Both passes validate against the same frozen references. Compare their
    # observed candidate columns, not N18 against N14 or N16.
    assert name == "comparison.json"
    prior = load(base / name)
    assert rows.keys() == prior.keys() and len(rows) == 454
    assert all(prior[k]["before"] == v["before"] for k, v in rows.items())
    emit(name, {k: compare(prior[k]["after"], v["after"]) for k, v in rows.items()})


def verify():
    assert load(out / "limits.json") == dict(
        undersized=dict(exit=101, reason="wrong ready capacity"),
        board=dict(exit=101, reason="reserve 2K for MSP"),
    )
    stations()
    previous.proofs()
    sizes()
    if "--static" in sys.argv:
        return
    jobs = load(out / "jobs.json")
    assert len(jobs) == 38 and not any(j["exit"] for j in jobs.values())
    assert len(jobs["ready"]["passed"]) >= 2 and len(jobs["checker"]["passed"]) >= 19
    tests = load(out / "tests.json")
    assert len(tests) == 20 and all(len(set(v)) == 4 for v in tests.values())
    for k in [*cases.cases, "capacity"]:
        assert sorted(tests["miri/" + k]) == sorted(tests["host/" + k])
    previous.emit = compare_archive
    with zipfile.ZipFile(out / "regression.zip") as z:
        previous.verify_archive(z)
        # Approval identifies an input scope. Check the new observations
        # against their own full-image receipts, not the historic ELF hashes.
        pins = P("host/contract-check/evidence.tsv").read_text().splitlines()
        fresh = (out / "review/candidate.tsv").read_text().splitlines()
        assert len(fresh) == len(pins) == 9 and fresh[0] == pins[0]
        audit = load(out / "review/sections.json")
        assert len(audit) == 8
        for candidate, approved in zip(fresh[1:], pins[1:], strict=True):
            target, key, digest, record = candidate.split()
            assert [target, key] == approved.split()[:2]
            arch = "arm" if target.startswith("thumb") else "ia32"
            name = f"{arch}-{key}.json"
            detail = audit[arch + "-" + key]
            assert detail["approved"] == approved.split()[2]
            assert detail["candidate"] == digest and ".text" in detail["sections"]
            data = z.read("n14/legacy/" + name)
            assert sha(data) == record
            assert json.loads(data) == dict(load(out / "review" / name), sha256=digest)
    emit(
        "manifest.json",
        dict(
            baseline="d741ac4c38c9008a0b5234d13f18c286c4611057",
            files={
                p.relative_to(out).as_posix(): sha(p.read_bytes())
                for p in out.rglob("*")
                if p.is_file() and p.name != "manifest.json"
            },
            sources={
                p.as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n"))
                for d in ("tools/n18", "examples/n18", "tools/n17", "examples/n17")
                for p in P(d).rglob("*")
                if p.is_file() and not {"target", "__pycache__"}.intersection(p.parts)
            },
        ),
    )
    print("PASS Miri and 454 paired observations, inventory and archive")


if __name__ == "__main__":
    verify()
