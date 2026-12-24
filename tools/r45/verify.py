"""Offline evidence consistency check. --seal only after a fresh capture and review."""

from index import B, D, O, index, sites, rows, sha
from pathlib import Path
import json, re, sys


def read(p):
    return json.loads(p.read_bytes())


def names(p):
    return p.read_text().splitlines()


def verify():
    assert [list(r.values()) for r in rows(O / "interfaces.csv")] == [
        list(map(str, r)) for r in index()
    ]
    assert [list(r.values()) for r in rows(O / "sites.csv")] == sites()
    assert {i for r in rows(O / "interfaces.csv") for i in r["invariants"].split()} == {
        f"F{x}" for x in range(1, 13)
    }
    for k, v in read(B / "sha256.json").items():
        assert sha(B / k) == v, k
    for r in rows(B / "driver.csv"):
        assert sha(Path(r["path"])) == r["lf_sha256"]
    m = rows(O / "miri.csv")
    expected = []
    for f in sorted((B / "miri").glob("*.txt")):
        for test in sorted(re.findall(r"^test (\S+) \.\.\. ", f.read_text(), re.M)):
            expected.append(dict(suite=f.stem, test=test))
    assert m == expected and len(m) == 86
    p = names(O / "public-miri.txt")
    q = names(O / "private-miri.txt")
    assert (
        sorted(p + ["model::fixed_points"]) == names(O / "public-host.txt")
        and len(p) == 5
    )
    assert q == names(O / "private-host.txt") and len(q) == 7
    assert {r["test"] for r in m if r["suite"] == "foundation"} == {
        x for x in q if x.startswith("tests::")
    }
    assert len(set(p + q)) == 12
    states = rows(O / "states.csv")
    assert {(r["model"], r["slots"]) for r in states} == {
        (a, b) for a in ("ledger", "stacks", "channel") for b in "234"
    }
    assert [
        sum(int(r[k]) for r in states) for k in ("states", "edges", "rejected")
    ] == [1366, 40839, 31235]
    cmds = rows(O / "commands.csv")
    assert (
        cmds == rows(B / "commands.csv")
        and len(cmds) == 59
        and len({r["group"] for r in cmds}) == 18
    )
    assert all(r["exit"] == "0" for r in cmds)
    frames = read(O / "frames.json")["images"]
    assert {(f["arch"], f["case"]) for f in frames} == {
        (a, b) for a in ("arm", "ia32") for b in ("kill", "terminate")
    }
    for f in frames:
        assert f["boot"] == "SCT*W" * 6 + "PASS\n" and len(f["runs"]) == 6
        for r in f["runs"]:
            assert r["post_free"] == 0 and r["first"] == r["initialization"][1]
            assert [x[0] for x in r["trace"][-3:]] == ["retire", "free", "returned"]
            assert r["last"] == [x for x in r["trace"] if x[0] in ("read", "write")][-1]
    irq = read(O / "interrupts.json")
    assert {x["arch"] for x in irq} == {"arm", "ia32"}
    for x in irq:
        assert x["denied"] == ["duplicate-init", "reentry", "invalid-vector"]
        assert len(x["masks"]) == 4 and all(y["restored"] for y in x["masks"])
        assert len(x["prefixes"]) == 2
    report = read(O / "downstream.json")
    assert len(report["images"]) == len(report["denied"]) == 12
    for v in rows(B / "samples.csv"):
        y = report["images"][v["arch"] + "-" + v["case"]]
        assert y["certificate"]["sha256"] == v["sha256"]
        assert " ".join(y["trace"].split()) == v["trace"]
        for a in y["certificate"]["areas"]:
            assert a["capacity"] - a["required"] == a["margin"] >= 0
    apps = read(O / "applications.json")
    for v in rows(O / "applications.csv"):
        assert (
            len(apps[v["role"] + "-" + v["arch"]])
            == int(v["exchanges"])
            == (5 if v["role"] == "thermal" else 116)
        )
    for mode in ("idle", "paced"):
        y = read(O / (mode + ".json"))
        assert y["counts"] == [5] * 20 and y["frames"] == apps["thermal-arm"]
        assert y["sha256"] == next(
            v["sha256"]
            for v in rows(O / "applications.csv")
            if v["role"] == "thermal" and v["arch"] == "arm"
        )
    assert len(rows(O / "burst.csv")) == 5
    assert len(rows(O / "tcb.csv")) == 9 and all(
        r["delta"] == "0" for r in rows(O / "tcb.csv")
    )
    assert len(rows(O / "cost.csv")) == 540
    assert len(rows(O / "images.csv")) == 185
    assert sum(bool(x["canonical"]) for x in rows(O / "images.csv")) == 56
    assert sum(bool(x["canonical"]) for x in rows(O / "cost.csv")) == 112
    for x in rows(O / "cost.csv"):
        assert int(x["isolated"]) - int(x["r44"]) == int(x["delta"])
        if x["canonical"]:
            assert (
                int(x["canonical"]) - int(x["r44"]) == int(x["canonical_delta"]) == 0
            ), x
        else:
            assert x["delta"] == "0", x
    for suite, n in [
        ("model", 32),
        ("matrix", 20),
        ("images", 16),
        ("samples", 12),
        ("applications", 4),
        ("cost", 34),
    ]:
        group = [x for x in rows(O / "images.csv") if x["suite"] == suite]
        assert len(group) == n
        if suite in ("images", "samples", "cost"):
            assert all(x["r44"] == x["isolated"] for x in group)
    files = {
        p.as_posix(): sha(p)
        for folder in (D, O)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
        and p.name != "manifest.json"
        and not {"target", "__pycache__"}.intersection(p.parts)
    }
    if sys.argv[1:] == ["--seal"]:
        (O / "manifest.json").write_text(
            json.dumps(files, indent=2) + "\n", newline="\n"
        )
    assert files == read(O / "manifest.json")
    print(
        "R45 PASS: bounded scope; 94 Miri suite cases, 59 commands, 9 fixed points; see burst.csv for UART limitations"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    verify()
