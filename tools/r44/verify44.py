"""Check the R44 archive and current sources without a build cache."""

from audit44 import OLD, OUT, read
import json, re, hashlib
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify_certificates():
    approved = json.loads(Path("tools/r44/review.json").read_bytes())
    evidence = json.loads((OUT / "certificates.json").read_bytes())
    assert evidence["negative"] == [
        "recursive edge",
        "unknown target",
        "dynamic stack",
        "dynamic stack",
    ]
    hashes = {r["arch"] + "-" + r["mode"]: r["elf"] for r in read(OUT / "external.csv")}
    hashes.update(
        {
            r["arch"] + "-" + r["policy"].split("::")[-1]: r["image"]
            for r in json.loads((OUT / "selection.json").read_bytes())
        }
    )
    assert approved == hashes and len(approved) == 12
    reports = evidence["images"]
    assert len(reports) == 12 and {r["certificate"]["image"] for r in reports} == set(
        approved
    )
    count = accepted = budgets = 0
    for r in reports:
        cert = r["certificate"]
        key = cert["image"]
        arch, mode = key.split("-")
        assert approved[key] == cert["sha256"]
        expected = {
            "event": "SAMPLE ALARM",
            "fifo": "A1 A2 B1 B2 B3",
            "priority": "A1 B1 B2 B3 A2",
        }.get(mode, "A1 B1 A2 B2 B3")
        assert r["trace"].split() == (expected + " DONE").split()

        def peak(name, chain=()):
            assert name not in chain
            frame, edges = cert["graph"][name]
            assert frame >= 0
            return frame + max(
                (peak(e, chain + (name,)) + (0 if arch == "arm" else 4) for e in edges),
                default=0,
            )

        (start,) = [n for n in cert["graph"] if n.endswith("runtime5start")]
        assert len(cert["indirect"]) == 3
        required = {}
        if arch == "arm":
            required["MSP"] = max(36, peak("boot"), peak("handle")) + 36
        else:
            required.update(
                bootstrap=max(8, 4 + peak("setup")), kernel=20 + peak("route")
            )
        for i in range(1 if mode == "event" else 2):
            required["task" + str(i)] = peak(start) + (68 if arch == "arm" else 48)
        assert {a["name"]: a["required"] for a in cert["areas"]} == required
        owners = (
            [0] if mode == "event" else [0, 0, 1, 1] if mode == "fifo" else [0, 1, 0, 0]
        )
        assert [item["owner"] for item in r["publication"]] == owners
        for item in r["publication"]:
            area = next(
                a for a in cert["areas"] if a["name"] == "task" + str(item["owner"])
            )
            lo, hi = item["window"]
            assert lo == area["low"] + 32 and hi == area["high"] - (
                32 if arch == "arm" else 12
            )
            assert lo <= item["restored"] + 32 <= hi
        for a in cert["areas"]:
            n = a["required"]
            assert (
                a["capacity"] == a["high"] - a["low"]
                and a["margin"] == a["capacity"] - n >= 0
            )
            assert [
                (t["limit"], t["accepted"])
                for t in r["budgets"]
                if t["area"] == a["name"]
            ] == [(n + 1, True), (n, True), (n - 1, False)]
            if not a["name"].startswith("task"):
                continue
            window = [w for w in r["window"] if w["task"] == a["name"]]
            assert len(window) == 8 and {w["case"] for w in window} == {
                "inside",
                "exact",
                "short",
                "misaligned",
                "upper",
                "above",
                "jump",
                "other",
            }
            for w in window:
                ok = w["case"] in ("inside", "exact", "upper")
                assert w["action"] == ("save" if ok else "halt")
                assert w["bytes"] == (32 if ok else 0)
                assert w["first"] == (w["sp"] - 32 if ok else None)
                count += 1
                accepted += int(ok)
        budgets += len(r["budgets"])
    assert (count, accepted, budgets) == (176, 66, 120)
    assert set(json.loads((OUT / "prologue.json").read_bytes())) == {"arm", "ia32"}


def clients44():
    report = json.loads((OUT / "downstream.json").read_bytes())
    assert len(report["cargo_checks"]) == 12 and {
        c[0] for c in report["cargo_checks"]
    } == set(report["images"])
    for path, h in report["sdk"].items():
        assert digest(Path(path)) == h, path
    assert len(report["denied"]) == 12
    for a in ("arm", "ia32"):
        assert [reason for arch, reason in report["denied"] if arch == a] == [
            "mandatory",
            "mandatory",
            "placement requires pool",
            "wait_tick",
            "unsafe",
            "client not reviewed",
        ]
    configs = json.loads(Path("sdk/kit-review.json").read_bytes())
    inputs = json.loads(Path("sdk/kit-clients.json").read_bytes())
    assert len(configs) == 12 and set(inputs) == {"hello", "dual", "custom"}
    table = read(OUT / "samples.csv")
    assert len(table) == 12 and {x["sha256"] for x in table} == set(configs)
    for name in inputs:
        source = Path("downstream", name, "src/lib.rs")
        assert digest(source) == inputs[name]
        n = sum(
            bool(l.strip()) and not l.lstrip().startswith("//")
            for l in source.read_text().splitlines()
        )
        item = next(r for r in read(OUT / "lines.csv") if r["package"] == name)
        assert (
            n == int(item["rust"])
            and n <= {"hello": 10, "dual": 30, "custom": 100}[name]
        )
    for r in table:
        arch, label = r["arch"], r["case"]
        result = report["images"][arch + "-" + label]
        c = result["certificate"]
        assert c["sha256"] == r["sha256"] and configs[c["sha256"]]["arch"] == arch
        assert len(c["indirect"]) == 3 and len(c["areas"]) == (
            1 if arch == "arm" else 2
        ) + (1 if label == "hello" else 2)
        assert all(
            x["required"] <= x["capacity"]
            and x["margin"] == x["capacity"] - x["required"]
            for x in c["areas"]
        )
        assert int(r["slots"]) == (1024 if arch == "arm" else 4096) * (
            1 if label == "hello" else 2
        )
        assert " ".join(result["trace"].split()) == r["trace"]
        assert (
            r["trace"]
            == {
                "hello": "Hello World! DONE",
                "dual": "A1 B1 A2 B2 DONE",
                "custom": "A1 TICK A2 B1 B2 DONE",
                "standard": "A1 TICK B1 A2 B2 DONE",
                "pool": "A1 HIGH TICK A2 B1 B2 DONE",
                "first": "A1 LOW TICK A2 B1 B2 DONE",
            }[label]
        )
        for part, needed in {
            "client6choose": label in ("pool", "first", "custom"),
            "wait_tick": label not in ("hello", "dual"),
            "memory6sample": label in ("pool", "first"),
            "__rust_alloc": False,
            "TT_WINDOW": True,
            "tt_check": True,
        }.items():
            assert any(part in k for k in result["symbols"]) == needed
    pair = read(OUT / "paired.csv")
    assert len(pair) == 4
    for r in pair:
        assert (
            int(r["delta_writable"])
            == int(r["r44_writable"]) - int(r["r43_writable"])
            == (0 if r["case"] == "dual" else -1024 if r["arch"] == "arm" else -4096)
        )
        assert r["r44_sha256"] in configs
    for r in read(OUT / "ia32-sections.csv"):
        row = next(
            x
            for x in read(OUT / (r["suite"] + ".csv"))
            if x["case"] == r["case"] and x["arch"] == "ia32"
        )
        prefix = "r" + r["version"] + "_"
        assert r["sha256"] == row[prefix + "sha256"]
        assert (
            r["loaded"]
            == row[
                prefix
                + (
                    "static_or_loaded_B"
                    if r["suite"] == "matrix"
                    else "static_ram_or_memsz"
                )
            ]
        )
    apps = json.loads((OUT / "applications.json").read_bytes())
    assert len(apps) == 4
    for row in read(OUT / "applications.csv"):
        assert (
            len(apps[row["role"] + "-" + row["arch"]])
            == int(row["exchanges"])
            == (5 if row["role"] == "thermal" else 116)
        )
    assert json.loads((OUT / "thermal-repeat.json").read_bytes()) == [5] * 20


def main():
    clients44()
    verify_certificates()
    report = json.loads((OUT / "loaded.json").read_bytes())
    for folder, field in (("r43", "old"), ("r44", "current")):
        assert {k: v[field] for k, v in report.items()} == json.loads(
            Path("tools", folder, "review.json").read_bytes()
        )
    assert all(v["identical_load"] for v in report.values())
    runs = json.loads((OUT / "interrupts.json").read_bytes())
    assert [r["arch"] for r in runs] == ["arm", "ia32"]
    for r in runs:
        assert r["sha256"] == next(
            x["r44_sha256"]
            for x in read(OUT / "model.csv")
            if x["case"] == "heap" and x["arch"] == r["arch"]
        )
        assert r["prefixes"] == (
            ["fault", "switch"] if r["arch"] == "arm" else ["stub2", "enter"]
        )
        assert r["denied"] == ["duplicate-init", "reentry", "invalid-vector"]
        assert len(r["masks"]) == 4 and all(
            m["accesses"] > 0 and m["restored"] for m in r["masks"]
        )
        assert {(m["masked"], m["nested"]) for m in r["masks"]} == {
            (a, b) for a in (False, True) for b in (False, True)
        }
    pio = read(OUT / "pio.csv")
    assert len(pio) == 6 and {(r["arch"], r["mode"]) for r in pio} == {
        (a, m) for a in ("arm", "ia32") for m in ("direct", "staged", "channel")
    }
    for r in pio:
        assert (
            r["source"]
            == json.loads(Path("tools/r44/clients.json").read_bytes())[r["mode"]]
        )
        assert r["trace"] == (
            "STOP REUSE LATE LOST DONE" if r["mode"] == "channel" else "COPY32 DONE"
        )
    for mode in ("client-cost", "selector-cost"):
        assert all(
            int(r["delta_initialized"]) == int(r["delta_writable"]) == 0
            for r in read(OUT / (mode + ".csv"))
        )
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
        ("selector-cost", 8),
    ]:
        rs = read(OUT / (item + ".csv"))
        assert len(rs) == n
        for row in rs:
            for k, d in row.items():
                if k.startswith("delta_") and d:
                    assert int(d) == int(row["r44_" + k[6:]]) - int(row["r43_" + k[6:]])
                    if item == "cost" and k != "delta_flash":
                        assert int(d) == 0
    assert {r["role"]: int(r["r44_joint_B"]) for r in read(OUT / "active.csv")} == {
        "monitor": 336,
        "actuator": 264,
        "gateway": 936,
    }
    assert {r["arch"] for r in read(OUT / "model.csv")} == {"arm", "ia32"}
    assert len(json.loads((OUT / "scenario.json").read_bytes())) == 2
    layouts = read(OUT / "layout.csv")
    assert len(layouts) == 12
    for x, y in zip(layouts[:6], layouts[6:], strict=True):
        assert x["role"] == y["role"] and int(y["state"]) == int(x["state"])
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
    for case in ("standard.txt", "custom.txt"):
        assert (
            passed(OUT / case) == passed(OUT / "miri" / case)
            and len(passed(OUT / case)) == 3
        )
    assert passed(OUT / "irqhost.txt") == passed(OUT / "miri/irq.txt")
    assert len(passed(OUT / "irqhost.txt")) == 9
    assert passed(OUT / "host.txt") == passed(OUT / "miri/grants.txt")
    assert sum(len(passed(p)) for p in (OUT / "miri").glob("*.txt")) == 86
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
    hashes = json.loads(Path("tools/r44/clients.json").read_bytes())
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
        "R44 PASS:",
        len(expected),
        "files, 18 groups / 59 commands, 86 Miri, 32 model boots, 6 previous client boots, 8 selector boots, 12 legacy B images, 12 standalone SDK images, 12 rejections, 176 prefix and 120 budget cases",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
