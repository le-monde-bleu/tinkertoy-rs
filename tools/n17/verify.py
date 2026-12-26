"""Read-only N17 verification. --record creates derived tables after collection."""

import csv, gzip, hashlib, io, json, sys, zipfile
from collections import Counter
from pathlib import Path as P
import station as test
from scope import scope
import observe as obs

assert __debug__
root = P("results/open-assembly")
out = root / "n17"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def emit(k, d):
    p = out / k
    b = (json.dumps(d, indent=2, sort_keys=True) + "\n").encode()
    if "--record" in sys.argv:
        p.write_bytes(b)
    assert p.read_bytes() == b, k


def stations():
    report = {}
    for a in ["arm", "ia32"]:
        for case, n in list(test.cases.items()) + [("five", 5), ("seven", 7)]:
            name = a + "-" + case
            v = load(out / (name + ".json"))
            assert v["exit"] == 0 and bytes.fromhex(v["serial"]) == test.expected(
                n, case
            )
            sizes = v["stack"]
            assert len(sizes) == n and all(i % 16 == 0 and i >= 512 for i in sizes)
            sections = v["sections"]
            data = sections[".data"] + sections[".bss"]
            file = (
                sections[".text"]
                + sections[".data"]
                + sections.get(".vectors", 0)
                + sections.get(".rodata", 0)
            )
            row = dict(tasks=n, payload=sum(sizes), elf=v["sha"], section_bytes=file)
            if a == "arm":
                assert sections[".stacks"] == sum(sizes) + 16 * n
                meta = v["meta"]
                assert meta["sha256"] == v["sha"]
                raw = gzip.decompress((out / (name + ".gz")).read_bytes())
                active = obs.ar.replay(meta, raw)
                assert active == v["active"]
                causes = []
                seq = obs.sequence(meta, raw, causes)
                assert seq == v["sequence"]
                if case in test.timed:
                    assert seq == [0] + [i for id in test.timed[case] for i in (id, 0)]
                    assert causes == [15, 11] * (n - 1)
                else:
                    assert seq == (
                        [0] + (test.order(n, case) + [0]) * 32 if n > 1 else [0]
                    )
                    assert all(x == 11 for x in causes)
                assert all(0 < active["peaks"][str(i)] < s for i, s in enumerate(sizes))
                row.update(
                    static=data,
                    arena=sections[".stacks"],
                    joint=active["joint"],
                    msp=active["kernel"],
                    transitions=len(seq) - 1,
                )
            else:
                assert sum(segment[1] for segment in v["loads"]) == file
                loaded = sum(segment[2] for segment in v["loads"])
                assert loaded >= file + sections[".bss"]
                row.update(loaded=loaded, padding=loaded - file - sections[".bss"])
            report[name] = row
        for case, reason in test.reject.items():
            if case == "too-large" and a == "ia32":
                continue
            assert load(out / f"{a}-{case}.json") == dict(exit=101, reason=reason)
    emit("station-sizes.json", report)
    print("PASS 20 static images; 1..8 tasks, two schedules, 13 compile refusals")


def proofs():
    p = P("host/contract-check")
    for row in (p / "open.tsv").read_text().splitlines():
        t, k, h = row.split()
        a = "arm" if t.startswith("thumb") else "ia32"
        receipt = (p / "review" / (t + ".txt")).read_bytes().replace(b"\r\n", b"\n")
        assert sha(receipt) == h
        f = out / "review" / (a + "-review.json")
        v = load(f)
        target, key, scope, edge, *decisions = v["report"].split()
        assert target == t and key == k == sha(f"{edge} {t} {scope}".encode())
        assert receipt.decode().splitlines() == [
            key,
            edge,
            "full-elf " + v["sha"],
            "review " + sha(f.read_bytes()),
        ]
        assert all("keep:" in s for s in decisions)
        assert v["history"] == load(root / "n14" / f.name)["history"]
    rows = (p / "evidence.tsv").read_text().splitlines()
    assert len(rows) == 9
    for row in rows[1:]:
        t, k, elf, h = row.split()
        f = (
            out
            / "review"
            / (("arm-" if t.startswith("thumb") else "ia32-") + k + ".json")
        )
        v = load(f)
        assert sha(f.read_bytes()) == h and v["sha256"] == elf
        assert v["trace"] == load(root / "n14/legacy" / f.name)["trace"] and v[
            "trace"
        ].endswith("PASS\n")
    print("PASS reviewed bindings, full protection and Lifecycle receipts")


def verify_archive(z):
    def read(k):
        return json.loads(z.read(k))

    def prior(k):
        return load(root / k)

    def rows(k):
        return list(csv.DictReader(io.StringIO(z.read(k).decode())))

    table = {}

    def compare(label, old, new, trace="history"):
        assert old[trace] == new[trace], label
        if "switches" in old:
            assert old["switches"] == new["switches"], label
        if "ia32_frames" in old:

            def words(x):
                return [
                    (i["byte"], [(f["slot"], f["eax"]) for f in i["frames"]])
                    for i in x["ia32_frames"]
                ]

            assert words(old) == words(new), label
        assert not any("rust_alloc" in s for s in new.get("symbols", []))

        def sizes(d):
            return d["sizes"] + [d.get("active", {}).get("joint", "")]

        x, y = sizes(old), sizes(new)
        table[label] = dict(
            before=x,
            after=y,
            delta=[j - i if i != "" else None for i, j in zip(x, y, strict=True)],
        )

    def replay(key, v):
        raw = gzip.decompress(z.read(key + ".gz"))
        assert v["meta"]["sha256"] == v.get("sha", v.get("sha256", v["meta"]["sha256"]))
        assert obs.ar.replay(v["meta"], raw) == v["active"], key
        if "switches" in v:
            assert obs.sequence(v["meta"], raw) == v["switches"], key

    for a in ["arm", "ia32"]:
        for group, variant, prefix in [
            ("n14-replay", m, "n12-arm-" + m + "-")
            for m in "old hand base open pool index borrow fixed".split()
        ] + [("n14-full", "", "n12-arm-n13-"), ("n14", "", "n12-arm-n14-run-")]:
            stem = (
                group
                + "/"
                + a
                + "-"
                + (variant + "-" if variant else "")
                + "images.json"
            )
            old, new = prior(stem), read(stem)
            assert old.keys() == new.keys(), stem
            for k, v in new.items():
                compare(stem + "/" + k, old[k], v)
                if a == "arm":
                    replay(group + "/" + prefix + k.replace(",", "-"), v)
                if group == "n14":
                    review = load(out / "review" / f"{a}-review.json")
                    assert v["report"].split()[:4] == review["report"].split()[:4]
                    assert ("ready=omit:reviewed" in v["report"]) == (
                        k in ("manual", "auto")
                    )
                    assert v["report"].split()[5:] == review["report"].split()[5:]
                    if k == "full":
                        assert v["sha"] == review["sha"]
        for g in ("n14", "n14-full", "n14-replay"):
            for suffix in ["held-wrap", "probe-wrap"] if g == "n14-full" else ["wrap"]:
                f = f"{g}/{a}-{suffix}.json"
                compare(f, prior(f), read(f))
        for g in ("n14-replay", "n14-full"):
            f = f"{g}/{a}-rejects.json"
            assert read(f).keys() == prior(f).keys()
        f = f"n14-replay/{a}-denied.json"
        assert len(read(f)) == 11 and read(f).keys() == prior(f).keys()
        for name, value in read(f).items():
            assert ("E0599" if name == "worker" else name) in value
        f = f"n14-replay/{a}-open.json"
        for k, v in read(f).items():
            compare(f + "/" + k, prior(f)[k], v, "trace")
            if a == "arm":
                replay("n14-replay/n11-arm-open-" + k.replace(",", "-"), v)
        f = f"n14/{a}-drift.json"
        assert read(f).keys() == prior(f).keys()
        for k, v in read(f).items():
            if isinstance(v, list):
                kept, bad = v
                assert "ready=keep:unmatched" in kept["report"] and bad["exit"] == 101
            elif k != "hot":
                assert v["exit"] == 101
    for name in ["external", "matched"]:
        f = "n14-replay/n10/" + name + ".json"
        for k, v in read(f).items():
            compare(
                f + "/" + k, prior(f)[k], v, "trace" if name == "matched" else "history"
            )
    for f in [
        "n14-replay/tests.json",
        "n14-replay/level-tests.json",
        "n14-replay/geometry-host.json",
        "n14-replay/geometry-miri.json",
        "n14-full/tests.json",
    ]:

        def canon(x):
            return (
                [dict(v, passed=sorted(v["passed"])) for v in x]
                if isinstance(x, list)
                else x
            )

        assert canon(read(f)) == canon(prior(f)), f
    print(
        "PASS N10..14, 124 comparison images, 20 protection images, hot-cache drift and wrap"
    )
    # Compare each consumer against the frozen Windows N16 run. Edge uses
    # calibrated request origins; the wire checker validates every transaction.
    sys.path.insert(0, "tools/n5")
    import n5.verify as oracle

    with zipfile.ZipFile(root / "n16/regression.zip") as base:
        frozen = lambda key: json.loads(base.read(key))
        configs = load(P("results/native/n5/images.json"))
        coverage = list(csv.DictReader(io.StringIO(base.read("coverage.csv").decode())))
        assert len(coverage) == 238
        boots = 0
        for row in coverage:
            a, r, k = row["arch"], row["role"], row["case"]
            key = f"{a}/{r}-{k}.json"
            old, new = frozen(key), read("n15/" + key)
            assert all(
                old[i] == new[i]
                for i in ("arch", "role", "case", "result", "key", "features")
            ), key
            if row["result"] == "reject":
                assert (
                    "overlapping clients require wire tags" in new["diagnostic"]
                    and "frames" not in new
                )
                continue
            boots += 1
            if r == "edge":
                cfg = configs["native/" + new["key"]]["config"]

                def semantic(v):
                    return oracle.semantic(
                        cfg,
                        [[f["path"], f["tx"], f["rx"]] for f in v["frames"]],
                        a,
                        v["base"],
                    )

                assert semantic(old) == semantic(new)
                old = dict(old, frames=new["frames"])
            if row["default"] == "1":
                other = read(f"n15/{a}/control-{r}.json")
                assert other["frames"] == new["frames"] or r == "edge"
                if r == "edge":
                    assert semantic(dict(other, base=new["base"])) == semantic(new)
                if a == "arm":
                    for side in (r + "-" + k, "control-" + r):
                        item = read("n15/activity/" + side + ".json")
                        replay("n15/activity/" + side, item)
                        assert (
                            item["meta"]["sha256"]
                            == read("n15/arm/" + side + ".json")["sha256"]
                        )
                    old = dict(
                        old,
                        active=frozen("activity/" + r + "-" + k + ".json")["active"],
                    )
                    new = dict(
                        new,
                        active=read("n15/activity/" + r + "-" + k + ".json")["active"],
                    )
            compare("n15/" + key, old, new, "frames")
        assert boots == 222
        for a in ("arm", "ia32"):
            files = [
                n
                for n in base.namelist()
                if n.startswith("external-" + a + "/")
                and n.endswith(".json")
                and P(n).stem not in ("negative", "package")
            ]
            assert len(files) == 19
            for f in files + [f"renamed-{a}/alternate.json"]:
                new = read("n15/" + f)
                compare("n15/" + f, frozen(f), new, "frames")
                if "meta" in new:
                    replay("n15/" + f[:-5], new)
                if "observations" in new:
                    assert bytes(
                        x["byte"] for x in new["observations"]
                    ) == bytes.fromhex("".join(x[1] for x in new["frames"]))
            assert read(f"n15/renamed-{a}/package.json") == read(
                f"n15/external-{a}/package.json"
            )
            neg = read(f"n15/external-{a}/negative.json")
            assert (
                "Dma" in neg["dma"]
                and "missing peer" in neg["bad-switch"]
                and "conflicting execution" in neg["held,event"]
            )
    print(
        "PASS 238 consumer mappings, 16 control images, 38 downstream boots, two renames"
    )
    legacy = "n14/legacy/"
    for f, n in [("units", 280), ("invalidations", 126), ("faults", 30)]:
        r = rows(legacy + f + ".csv")
        assert len(r) == n and r == list(
            csv.DictReader((root / legacy / (f + ".csv")).read_text().splitlines())
        )
    count = decisions = 0
    for a in ["arm", "ia32"]:
        for group in ["matrix", "sampler"]:
            stem = legacy + group + "-" + a
            ds = rows(stem + "-decisions.csv")
            assert ds == list(
                csv.DictReader(
                    (root / (stem + "-decisions.csv")).read_text().splitlines()
                )
            )
            decisions += len(ds)
            uart = read(stem + "-uart.json")
            for item in rows(stem + "-sizes.csv"):
                assert sha(json.dumps(uart[item["trace"]]).encode()) == item["trace"]
                count += 1
    assert (count, decisions) == (174, 582)
    assert (
        read("n14/same-path.json")["current"] == read("n14/same-path.json")["76f1dc6"]
    )
    history = "n14-replay/regression/"
    exits = read(history + "exits.json")
    commands = rows(history + "n6/regression.csv")
    assert len(exits) == 38 and not any(exits.values())
    assert (
        len(commands) == 59
        and len(set(r["group"] for r in commands)) == 18
        and all(r["exit"] == "0" for r in commands)
    )
    print(
        "PASS 38 historical jobs, 59 legacy commands, 174 contract boots, 582 decisions"
    )
    emit("comparison.json", table)


if __name__ == "__main__":
    stations()
    proofs()
    emit("scope.json", scope())
    if "--static" in sys.argv:
        sys.exit(0)
    jobs = load(out / "jobs.json")
    assert not any(j["exit"] for j in jobs.values())
    assert len(jobs["ready"]["passed"]) >= 2 and len(jobs["checker"]["passed"]) >= 19
    tests = load(out / "tests.json")
    assert len(tests) == 18 and all(len(set(v)) == 4 for v in tests.values())
    for k in test.cases:
        assert sorted(tests["miri/" + k]) == sorted(tests["host/" + k])
    with zipfile.ZipFile(out / "regression.zip") as z:
        verify_archive(z)
    emit(
        "manifest.json",
        dict(
            files={
                p.relative_to(out).as_posix(): sha(p.read_bytes())
                for p in out.rglob("*")
                if p.is_file() and p.name != "manifest.json"
            },
            sources={
                p.as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n"))
                for d in ("tools/n17", "examples/n17")
                for p in P(d).rglob("*")
                if p.is_file() and not {"target", "__pycache__"}.intersection(p.parts)
            },
        ),
    )
    print("PASS Miri, scope accounting, source and result index")
