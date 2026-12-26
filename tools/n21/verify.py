"""Recompute the N21 tables from execution records, not console summaries."""

from pathlib import Path as P
import csv, json, gzip, hashlib, sys, zipfile, collections, re
from scope import audit, sha, root, out, base

sys.path[:0] = ["tools/n18", "tools/n5", "tools/n4"]
import station, run5, replay

assert __debug__
baseline = root / "n20"


def get(p):
    return json.loads(p.read_bytes())


def emit(name, v):
    p = out / name
    if "--record" in sys.argv:
        p.write_text(
            json.dumps(v, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
            encoding="utf8",
            newline="\n",
        )
    assert get(p) == v, name


def pair(x, y):
    assert len(x) == len(y)
    return dict(
        before=x,
        after=y,
        delta=[
            v - u if isinstance(u, int) and isinstance(v, int) else None
            for u, v in zip(x, y)
        ],
    )


def play(path, x):
    data = gzip.decompress(path.read_bytes())
    m = x["meta"]
    assert (
        len(data) == 32 * m["records"] + 8
        and int.from_bytes(data[-8:], "little") == m["instructions"]
    )
    assert station.obs.ar.replay(m, data) == x["active"], path
    return data


def stations():
    totals = {}
    sizes = get(baseline / "station-sizes.json")
    assert len(sizes) == 29
    for k in sizes:
        old = get(baseline / (k + ".json"))
        path = out / "stations" / (k + ".json")
        x = get(path)
        assert old["serial"] == x["serial"] and old["stack"] == x["stack"], k

        def size(v):
            s = v["sections"]
            n = sum(s.get(l, 0) for l in (".vectors", ".text", ".rodata", ".data"))
            if k.startswith("arm"):
                return [
                    n,
                    s[".data"] + s[".bss"],
                    s[".stacks"],
                    v["active"]["kernel"],
                    v["active"]["joint"],
                ]
            assert n == sum(f[1] for f in v["loads"])
            return [n, sum(f[2] for f in v["loads"])]

        if k.startswith("arm"):
            raw = play(path.with_suffix(".gz"), x)
            assert x["meta"]["sha256"] == x["sha"]
            assert (
                x["sequence"] == station.obs.sequence(x["meta"], raw) == old["sequence"]
            )
        totals[k] = pair(size(old), size(x))
    station.reject["bad-stack"] = "invalid stack geometry"
    for a in ["arm", "ia32"]:
        for k, v in station.reject.items():
            if k == "too-large" and a == "ia32":
                continue
            assert get(out / "stations" / f"{a}-{k}.json") == dict(exit=101, reason=v)
    assert get(out / "stations/limits.json") == get(baseline / "limits.json")
    emit("station-comparison.json", totals)
    print("PASS 29 stations, 21 negative cases")


def clients(z):
    table = {}
    rows = list(csv.DictReader(open("results/native/n7/coverage.csv")))
    assert len(rows) == 238
    count = 0
    for a in ["arm", "ia32"]:
        cfg = {k: v for k, v, _ in run5.candidates(a)}
        for row in rows:
            if row["arch"] != a:
                continue
            role = row["role"]
            k = role + "-" + row["case"]
            f = a + "/" + k + ".json"
            old = json.loads(z.read("n15/" + f))
            cur = get(out / f)
            assert all(row[key] == old[key] == cur[key] for key in row)
            if row["result"] != "plan":
                assert (
                    "overlapping clients require wire tags" in cur["diagnostic"]
                    and "sizes" not in cur
                )
                count += 1
                continue
            assert (
                cur["no_heap"]
                and cur["diagnostic"] is None
                and len(cur["sha256"]) == 64
            )
            frames = cur["frames"]
            if role in ("sampler", "edge"):
                run5.check(None, role, cfg[k], a, cur.get("base"), frames)
            if role == "edge":
                # Wire responses include live SPs and elapsed time. Both ports
                # must pass the address, payload and restore oracle separately.
                run5.check(None, role, cfg[k], a, old["base"], old["frames"])
                assert [(r["tx"], r["path"]) for r in frames] == [
                    (r["tx"], r["path"]) for r in old["frames"]
                ]
            elif (
                role in ("monitor", "thermal", "actuator")
                or role == "pipeline"
                and a == "arm"
            ):
                assert frames[0][0] == old["frames"][0][0] == ""
                assert frames[0][1][:8] == old["frames"][0][1][:8]
                assert frames[1:] == old["frames"][1:]
            else:
                assert frames == old["frames"], k
            table[a + "/" + k] = pair(old["sizes"], cur["sizes"])
        opts = dict(replay.recipes())
        assert len(opts) == len(P("tools/n4/recipes.txt").read_text().splitlines())
        for k, v in opts.items():
            rec = get(out / ("recipes-" + a) / ("lifecycle-" + k + ".json"))
            assert (
                rec["frames"] == replay.m.oracle(v["scheduler"]) and rec["no_heap"]
            ), k
    assert len(table) == 222 and count == 16
    emit("applications.json", table)
    print("PASS 238 application cases and", 2 * len(opts), "lifecycle runs")


def trace(z):
    rows = {}
    for k, val in get(root / "n15/defaults.json").items():
        a, r = k.split("/")
        case = r + "-" + val["case"]
        app = get(out / ("defaults-" + a) / (case + ".json"))
        assert app["no_heap"] and not app["features"]
        fields = pair(
            json.loads(z.read("n15/" + a + "/" + case + ".json"))["sizes"], app["sizes"]
        )
        if a == "arm":
            f = out / "activity" / (case + ".json")
            j = get(f)
            assert j["meta"]["sha256"] == app["sha256"]
            play(f.with_suffix(".gz"), j)
            before = json.loads(z.read("n15/activity/" + case + ".json"))
            keys = ["kernel", "user", "joint"]
            fields["activity"] = pair(
                *[[v["active"][t] for t in keys] for v in [before, j]]
            )
        rows[k] = fields
    emit("defaults.json", rows)
    print("PASS 8 ARM traces and 16 default pairs")


def comparisons(z):
    keys = get(baseline / "comparison.json")
    assert len(keys) == 454
    rows = {}
    for k in keys:
        file, _, case = k.partition(".json")
        file += ".json"
        case = case.lstrip("/")
        group, name = file.split("/", 1)
        folder = {
            "n14-full": "full",
            "n14": "review",
            "n14-replay": "replay",
            "n15": "",
        }[group]
        if folder == "replay" and "-images.json" in name and "-fixed-" not in name:
            folder = "controls"
        before = json.loads(z.read(file))
        after = get(out / folder / name)
        if case:
            before, after = before[case], after[case]
        if not (group == "n15" and name.split("/")[0] in ["arm", "ia32"]):
            for field in ["history", "frames", "switches", "trace", "binding"]:
                if field in before:
                    assert before[field] == after[field], (k, field)
        old = keys[k]["after"]
        assert old[:4] == before["sizes"], k
        size = after["sizes"] + [after.get("active", {}).get("joint", "")]
        if (
            old[4] != ""
            and size[4] == ""
            and group == "n15"
            and name.startswith("arm/")
        ):
            size[4] = get(out / "activity" / name.split("/")[1])["active"]["joint"]
        assert (old[4] == "") == (size[4] == ""), k
        rows[k] = pair(old, size)
    emit("comparison.json", rows)
    print("PASS 454 paired records")


def proofs():
    iso = get(out / "isolation.json")
    assert iso["host"] == iso["miri"] and len(iso["host"]) == 4
    assert get(out / "full/exhaustion.json") == dict(
        runner="host", passed="serial_never_wraps", requests=65535, exit=0
    )
    pin = P("host/contract-check/open.tsv")
    for a, line in zip(["arm", "ia32"], pin.read_text().splitlines(), strict=True):
        for bad in ["raw", "private", "unknown"]:
            assert iso[a][bad]["exit"] == 101
        t, k, h = line.split()
        raw = (out / "review" / (a + "-review.json")).read_bytes()
        r = json.loads(raw)
        assert sha((pin.parent / "review" / (t + ".txt")).read_bytes()) == h
        assert r["report"].split()[:2] == [t, k]
        assert (
            sha(
                f"{k}\n{r['report'].split()[3]}\nfull-elf {r['sha']}\nreview {sha(raw)}\n".encode()
            )
            == h
        )
        d = get(out / "review" / (a + "-drift.json"))
        assert len(d) == 15 and d.pop("hot")["exit"] == 0
        for key, v in d.items():
            if isinstance(v, list):
                assert (
                    v[0]["exit"] == 0
                    and "ready=keep:" in v[0]["report"]
                    and v[1]["exit"] == 101
                ), key
            else:
                assert v["exit"] == 101
        b = get(out / "review" / ("bind21" + a + ".json"))
        assert (
            b["clean"] == b["restored"]
            and "omit:reviewed" in b["clean"]
            and "keep:unmatched" in b["changed"]
            and b["manual"]["exit"] == 101
        )
        assert len(get(out / ("external-" + a) / "negative.json")) == 3
        assert (out / ("renamed-" + a) / "alternate.json").exists()
    stress = get(out / "stress.json")
    for key, case, n in [("edge", "12", 96), ("thermal", "0", 32)]:
        assert stress[key] == dict(
            sha256=get(out / f"defaults-arm/{key}-{case}.json")["sha256"], runs=n
        )
    print("PASS evidence and drift, 128 immediate UART trials")


def raw_traces():
    tested = set()
    for folder in (
        "review",
        "full",
        "controls",
        "replay",
        "external-arm",
        "renamed-arm",
    ):
        d = out / folder
        for path in d.glob("*.gz"):
            name = path.stem
            if folder.endswith("-arm"):
                x = get(path.with_suffix(".json"))
            elif "repeat-" in name:
                key = "held,stats" if "held" in name else name.split("-")[-2]
                x = get(d / "stack.json")[key][int(name[-1])]
            else:
                if folder == "review":
                    f = "arm-images"
                    prefix = "n12-arm-n14-run-"
                elif folder == "full":
                    f = "arm-images"
                    prefix = "n12-arm-n13-"
                elif name.startswith("n11-"):
                    f = "arm-open"
                    prefix = "n11-arm-open-"
                else:
                    mode = name.split("-")[2]
                    f = "arm-" + mode + "-images"
                    prefix = "n12-arm-" + mode + "-"
                x = get(d / (f + ".json"))[name.removeprefix(prefix).replace("-", ",")]
            play(path, x)
            tested.add(path)
    assert len(tested) == 107, len(tested)
    print("PASS 107 additional traces")


def receipts():
    jobs = get(P("tools/n21/commands.json"))
    if "--record" in sys.argv:
        records = {}

        def collect(p):
            return re.findall(
                r"test result: ok\. (\d+) passed", p.read_text(errors="replace")
            )

        for name in jobs:
            f = P("target/x21" + name + ".log")
            e = f.with_suffix(".exit")
            assert (
                e.stat().st_mtime >= f.stat().st_mtime and e.read_text().strip() == "0"
            ), name
            records[name] = dict(exit=0, passed=list(map(int, collect(f))))
        for key in ["capacity18"] + [
            "n17-miri-" + k
            for k in "default single pair triple four eight reverse uniform".split()
        ]:
            assert collect(P("target") / (key + ".log")) == (
                ["4", "4"] if key == "capacity18" else ["4"]
            ), key
        records["station"]["miri"] = 36
        records["install"]["miri"] = sum(
            int(i)
            for p in (P.home() / "N21-unified").glob("miri-*.log")
            for i in collect(p)
        )
        emit("jobs.json", records)
    runs = get(out / "jobs.json")
    assert runs.keys() == jobs.keys() and not any(v["exit"] for v in runs.values())
    counts = {k: runs[k]["miri"] for k in ["install", "station"]}
    for k, n in [
        ("thermal", 1),
        ("life", 10),
        ("routes", 4),
        ("checker", 8),
        ("ready", 1),
        ("req", 7),
    ]:
        assert sum(runs[k]["passed"]) == n * 2
        counts[k] = n
    for k in ["full/tests", "replay/tests", "replay/level-tests"]:
        counts[k] = sum(
            len(v["passed"]) for v in get(out / (k + ".json")) if v["runner"] == "miri"
        )
    counts["geometry"] = len(get(out / "replay/geometry-miri.json")["passed"])
    counts["isolation"] = len(get(out / "isolation.json")["miri"])
    emit("miri.json", counts)
    print("PASS", len(jobs), "jobs,", sum(counts.values()), "Miri case executions")


def manifest():
    paths = {}
    for folder in [out, P("tools/n21")]:
        for p in folder.rglob("*"):
            if (
                p.is_file()
                and not {"target", "__pycache__"} & set(p.parts)
                and p != out / "manifest.json"
            ):
                b = p.read_bytes()
                paths[p.as_posix()] = sha(
                    b if folder == out else b.replace(b"\r\n", b"\n")
                )
    emit("manifest.json", dict(base=base, files=paths))


if __name__ == "__main__":
    assert not "--record" in sys.argv or __debug__
    for f, h in get(baseline / "manifest.json")["files"].items():
        assert sha((baseline / f).read_bytes()) == h, f
    emit("scope.json", audit())
    receipts()
    proofs()
    stations()
    with zipfile.ZipFile(baseline / "regression.zip") as z:
        assert z.testzip() is None
        clients(z)
        trace(z)
        comparisons(z)
    raw_traces()
    manifest()
    print("PASS N21")
