"""Offline review: no compiler, caches or git checkout required."""

import sys, statistics
from pathlib import Path
from metrics import B, O, read, load, dump, sha, stats
from figure import figure
from legacy import REV

D = Path("tools/r46")


def verify():
    assert __debug__
    inp = load(O / "inputs.json")
    assert inp["revision"] == REV and inp["pins"] == load(B / "r44/pins.json")
    for file, key in [("inputs", "inputs"), ("driver", "drivers")]:
        p = B / f"r44/{file}.csv"
        assert sha(p) == inp[key]
        for v in read(p):
            assert sha(Path(v["path"])) == v["lf_sha256"], v
    assert sha(B / "r45/manifest.json") == inp["r45"]
    jobs = read(O / "commands.csv")
    assert (
        len(jobs) == 59
        and len({x["group"] for x in jobs}) == 18
        and all(x["exit"] == "0" for x in jobs)
    )
    assert jobs == read(B / "r45/commands.csv")
    m = read(O / "miri.csv")
    assert m[:86] == read(B / "r45/miri.csv") and len(m) == 94
    assert len({(v["suite"], v["test"]) for v in m}) == 94
    assert "R36 snapshot PASS 1443" in (O / "historical.txt").read_text()
    clients = load(O / "clients.json")
    sources = load(O / "packages.json")
    approved = load(Path("sdk/kit-review.json"))
    ir = load(O / "ir.json")
    assert len(clients) == len(ir) == len(approved) == 12
    assert {v["sha256"] for v in clients.values()} == set(approved)
    assert len(load(O / "rejections.json")["sdk"]) == 12
    for name in ["hello", "dual", "custom"]:
        for arch in ["arm", "ia32"]:
            case = clients[arch + "-" + name]
            for f, body in sources[name].items():
                assert body == Path("downstream", name, f).read_text(encoding="utf8")
            assert case["config"] == sources[name]["system.toml"]
            assert (
                int(case["lines"]["rust"])
                <= {"hello": 10, "dual": 30, "custom": 100}[name]
            )
    for key, r in clients.items():
        assert all(r[x] for x in ("functionality", "admission", "line_limit"))
        assert " ".join(r["actual"].split()) == r["expected"]
        assert all(
            a["capacity"] - a["required"] == a["margin"] >= 0 for a in r["areas"]
        )
        assert ir[key]["release"] == r["sha256"] and ir[key]["same_load"]
    assert len(read(O / "lcs.csv")) == 12
    loc = read(O / "locations.csv")
    for r in read(O / "lcs.csv"):
        lines = [x for x in loc if (x["case"], x["arch"]) == (r["case"], r["arch"])]
        assert len({(x["path"], x["line"]) for x in lines}) == int(r["source_lines"])
        assert int(r["foundation"]) == sum(x["owner"] == "foundation" for x in lines)
        assert int(r["unknown"]) + sum(
            int(x["direct"]) + int(x["inline"]) for x in lines
        ) == int(r["ir_lines"])
    for g in read(O / "scope.csv"):
        group = [
            x
            for x in read(O / "membership.csv")
            if x["version"] == g["version"] and g["scope"] in x["scopes"].split()
        ]
        assert len(group) == int(g["files"]) and sum(
            int(x["code"]) for x in group
        ) == int(g["code"])
    pairs = read(O / "paired.csv")
    assert len(pairs) == 16
    for r in pairs:
        for k in ("file", "ram_or_load", "reserved"):
            if r["r36_" + k]:
                assert int(r["r46_" + k]) - int(r["r36_" + k]) == int(r["delta_" + k])
    samples = read(O / "batches.csv")
    assert len(samples) == 186 and len(read(O / "statistics.csv")) == 12
    for r in read(O / "statistics.csv"):
        points = [x for x in samples if x["role"] == r["role"]]
        row = next(x for x in pairs if x["role"] == r["role"] and x["arch"] == "arm")
        assert len(points) == 62 and all(
            p["hash"] == row[p["version"] + "_sha256"] for p in points
        )
        a, b = [
            [
                int(p[r["metric"]])
                for p in points
                if p["version"] == v and int(p["batch"])
            ]
            for v in ("r36", "r46")
        ]
        assert len(a) == len(b) == 30
        assert list(map(float, list(r.values())[3:15])) == stats(a) + stats(b) + stats(
            [y - x for x, y in zip(a, b)]
        )
        assert float(r["paired_median_pct"]) == round(
            statistics.median((y / x - 1) * 100 for x, y in zip(a, b)), 3
        )
    assert (O / "arm.svg").read_text(encoding="utf8") == figure()
    cross = load(O / "cross.json")
    assert len(cross) == 16
    for role, policies, queues in (
        ("pipeline", ["multi", "scan"], ["shift", "circular"]),
        ("lifecycle", ["round_robin", "feedback"], ["lazy", "linked"]),
    ):
        for arch in ("arm", "ia32"):
            group = [x for x in cross if x["role"] == role and x["arch"] == arch]
            assert {(x["policy"], x["queue"]) for x in group} == {
                (p, q) for p in policies for q in queues
            }
            normalized = []
            for item in group:
                cfg = item["config"]
                plan = cfg if role == "pipeline" else cfg["scheduler"]
                assert (
                    plan.pop("scheduler" if role == "pipeline" else "policy")
                    == item["policy"]
                )
                assert plan.pop("queue") == item["queue"]
                normalized.append(cfg)
                assert item["observed"] == item["expected"]
            assert all(x == normalized[0] for x in normalized)
    stable = read(O / "stable.csv")
    assert len(stable) == 36
    for key in {(x["case"], x["arch"]) for x in stable}:
        same = [
            x for x in stable if x["mode"] == "fixed" and (x["case"], x["arch"]) == key
        ]
        assert (
            len(same) == 2
            and same[0]["elf_sha256"] == same[1]["elf_sha256"]
            and same[0]["load_sha256"] == same[1]["load_sha256"]
        )
    assert (
        len(read(O / "summary.csv")) == 32
        and len(read(O / "matrix.csv")) == 20
        and len(read(O / "cost.csv")) == 34
    )
    assert load(O / "thermal.json")["counts"] == [5] * 20
    assert all(
        len(f["runs"]) == 6 and all(r["post_free"] == 0 for r in f["runs"])
        for f in load(O / "frames.json")["images"]
    )
    assert all(
        len(x["masks"]) == 4 and all(y["restored"] for y in x["masks"])
        for x in load(O / "interrupts.json")
    )
    files = {
        p.as_posix(): sha(p)
        for root in (D, O)
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != "manifest.json" and "__pycache__" not in p.parts
    }
    if sys.argv[1:] == ["--seal"]:
        dump("manifest.json", files)
    assert files == load(O / "manifest.json")
    print(
        "R46 verified: 59 regression commands, 94 Miri cases, 12 images, 186 trace boots, 6 paired rebuild controls"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    verify()
