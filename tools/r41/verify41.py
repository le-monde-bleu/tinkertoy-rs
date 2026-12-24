"""Check the R41 archive and current sources without a build cache."""

from audit41 import OLD, OUT, read
import json, re, hashlib
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    expected = json.loads((OUT / "sha256.json").read_bytes())
    assert expected == {
        p.relative_to(OUT).as_posix(): digest(p)
        for p in OUT.rglob("*")
        if p.is_file() and p.name != "sha256.json"
    }
    for path in ["inputs.csv", "driver.csv"]:
        for row in read(OUT / path):
            assert digest(Path(row["path"])) == row["lf_sha256"], row["path"]
    assert json.loads((OUT / "pins.json").read_bytes()) == json.loads(
        (OLD / "pins.json").read_bytes()
    )
    assert (OUT / "miri-version.txt").read_text().strip() == (
        OLD / "miri-version.txt"
    ).read_text().strip()
    assert read(OUT / "commands.csv") == read(OLD / "commands.csv")
    assert json.loads((OUT / "graphs.json").read_bytes()) == json.loads(
        (OLD / "graphs.json").read_bytes()
    )
    assert len(read(OUT / "sites.csv")) == len(read(OLD / "sites.csv"))
    for item, n in [
        ("probe-arm", 20),
        ("probe-uniform", 4),
        ("probe-policies", 22),
        ("images", 16),
        ("active", 3),
        ("matrix", 20),
        ("model", 32),
        ("cost", 34),
        ("client-cost", 4),
    ]:
        rs = read(OUT / (item + ".csv"))
        assert len(rs) == n
        for row in rs:
            for k, d in row.items():
                if k.startswith("delta_") and d:
                    assert int(d) == int(row["r41_" + k[6:]]) - int(row["r40_" + k[6:]])
                    if item == "cost" and k != "delta_flash":
                        assert int(d) == 0
    assert {r["role"]: int(r["r41_joint_B"]) for r in read(OUT / "active.csv")} == {
        "monitor": 336,
        "actuator": 256,
        "gateway": 920,
    }
    assert {r["arch"] for r in read(OUT / "model.csv")} == {"arm", "ia32"}
    assert len(json.loads((OUT / "scenario.json").read_bytes())) == 2
    layouts = read(OUT / "layout.csv")
    assert len(layouts) == 12
    for x, y in zip(layouts[:6], layouts[6:], strict=True):
        assert x["role"] == y["role"] and int(y["state"]) == int(x["state"]) + 4
    policies = read(OUT / "policies.csv")
    assert {(r["case"], r["arch"]) for r in policies} == {
        (c, a)
        for c in ("heap", "bitmap_heap", "buddy_heap", "retain")
        for a in ("arm", "ia32")
    }
    assert len({r["cycle"] for r in policies}) == 1
    assert json.loads((OUT / "rejections.json").read_bytes()) == json.loads(
        (OLD / "rejections.json").read_bytes()
    )
    assert len(json.loads((OUT / "grant-rejections.json").read_bytes())) == 5
    assert [
        (r["arch"], r["mode"], r["serial"]) for r in read(OLD / "external.csv")
    ] == [(r["arch"], r["mode"], r["serial"]) for r in read(OUT / "external.csv")]

    def passed(p):
        t = p.read_text()
        assert "FAILED" not in t
        count = sum(
            map(
                int,
                re.findall(r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", t),
            )
        )
        names = sorted(re.findall(r"^test (\S+) \.\.\. ", t, re.M))
        assert len(names) == count and count
        return names

    for p in (OLD / "miri").glob("*.txt"):
        if p.name == "stackmiri.txt":
            assert set(passed(p)) <= set(passed(OUT / "miri" / p.name))
        else:
            assert passed(p) == passed(OUT / "miri" / p.name)
    assert passed(OUT / "host.txt") == passed(OUT / "miri/grants.txt")
    assert sum(len(passed(p)) for p in (OUT / "miri").glob("*.txt")) == 69
    assert passed(OUT / "stackhost.txt") == passed(OUT / "miri/stackmiri.txt")
    assert len(read(OUT / "commands.csv")) == 59
    for case in json.loads((OUT / "scenario.json").read_bytes()).values():
        assert case["output"] == "REUSE LIMIT\nLIFO\nDONE\n"
    orders = {
        "fifo": "A1 A2 B1 B2 B3 DONE",
        "priority": "A1 B1 B2 B3 A2 DONE",
        "tt_foundation::rotate": "A1 B1 A2 B2 B3 DONE",
        "queue": "A1 B1 A2 B2 B3 DONE",
    }
    clients = json.loads((OUT / "selection.json").read_bytes())
    hashes = json.loads(Path("tools/r41/clients.json").read_bytes())
    assert len(clients) == 8 and {(r["arch"], r["policy"]) for r in clients} == {
        (a, p) for a in ("arm", "ia32") for p in orders
    }
    for row in clients:
        assert row["source"] == hashes[row["policy"]]
        assert row["trace"].split() == orders[row["policy"]].split()
    assert set(json.loads((OUT / "context-rejections.json").read_bytes())) == {
        "forge",
        "write_sp",
        "saved_frame",
        "raw_entry",
        "return_address",
        "stale",
    }
    images = json.loads((OUT / "frames.json").read_bytes())["images"]
    assert {(r["arch"], r["case"]) for r in images} == {
        (a, c) for a in ("arm", "ia32") for c in ("kill", "terminate")
    }
    for image in images:
        assert image["boot"] == "SCT*W" * 6 + "PASS\n"
        assert len(image["runs"]) == 6
        for i, r in enumerate(image["runs"]):
            assert r["cycle"] == i and r["post_free"] == 0 and r["first"][0] == "write"
            assert r["initialization"][0][0] == "spawn"
            assert r["initialization"][1] == r["first"]
            assert [v[0] for v in r["trace"][-3:]] == ["retire", "free", "returned"]
            assert r["last"] == [v for v in r["trace"] if v[0] in ("read", "write")][-1]
            if image["case"] == "terminate" and i % 2:
                observed = [
                    event
                    for event in r["trace"]
                    if event[0] in ("receive-continue", "clock", "preempted")
                ]
                assert observed == [
                    ["receive-continue"],
                    ["clock", 1, "child"],
                    ["clock", 2, "parent"],
                    ["preempted"],
                ]
            if image["case"] == "kill" and i % 2 == 0:
                assert r["last"][0] == "write" and r["last"][-1] == 37
    print(
        "R41 PASS:",
        len(expected),
        "files, 18 groups / 59 commands, 69 Miri, 32 model boots, 6 previous client boots, 8 selector boots",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
