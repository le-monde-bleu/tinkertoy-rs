"""Portable offline checks for the N1 capture. No SDK or simulator import."""

import csv, hashlib, json, sys
from pathlib import Path
from itertools import product

OUT = Path("results/native/n1")


def read(name):
    return json.loads((OUT / name).read_bytes())


def rows(p):
    with p.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def validate(live):
    pins = read("toolchain.lock")
    assert pins["commit"] == "6ab3f0e4372546619b2c816e57063401ff15431b"
    assert pins["inputs"] == json.loads(
        Path("results/paper/r36/inputs.json").read_bytes()
    )
    assert len(pins["inputs"]) == 19
    if live:
        for path, d in pins["inputs"].items():
            assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == d, path
    assert len(rows(OUT / "python.csv")) == 169
    fields = rows(OUT / "role-map.csv")
    assert len({(r["role"], r["field"]) for r in fields}) == len(fields) == 41
    assert len(rows(OUT / "contracts.csv")) == 20
    for a, b in zip(
        rows(OUT / "contracts.csv"),
        rows(Path("results/paper/r36/contracts.csv")),
        strict=True,
    ):
        for k in ["operation", "authority", "digest", "source"]:
            assert a[k] == b[k]
        assert (a["obligations"], a["invalidated_by"]) == (b["guarantees"], b["inputs"])
    c = rows(OUT / "candidates.csv")
    assert len(c) == 238 and sum(r["result"] == "plan" for r in c) == 222
    assert read("negative.json") == json.loads(
        Path("results/route-a-model/model/negative.json").read_bytes()
    )
    a, b = Path("results/paper/r34"), rows(OUT / "baseline.csv")
    for f, n in [("diagnostics", 37), ("selection", 192), ("pins", 70)]:
        cases = rows(a / (f + ".csv"))
        assert len(cases) == n
        if f != "pins":
            assert all(
                r["expected"] == r.get("accepted", r.get("observed")) for r in cases
            )
    plans = read("plans.json")
    decisions = read("decisions.json")
    traces = read("traces.json")
    roles = "edge lifecycle pipeline monitor actuator gateway sampler thermal".split()
    archs = ["arm", "ia32"]
    assert set(plans) == {r + "/" + a for r, a in product(roles, archs)}
    assert set(decisions) == {
        "/".join(x)
        for x in product(
            ["edge", "lifecycle", "sampler"], archs, ["full", "auto", "manual"]
        )
    }
    assert set(traces) == set(decisions) | {k + "/default" for k in plans}
    assert len(b) == len(traces) == 34
    seen = set()
    for row in b:
        r, a, mode = [row[x] for x in ("role", "arch", "mode")]
        k = f"{r}/{a}/{mode}"
        assert k not in seen and row["replay"] == "PASS"
        seen.add(k)
        log = traces[k]
        assert int(row["flash_or_filesz"]) > 0 and len(row["sha256"]) == 64
        if live:
            elf = Path(
                "target",
                f"n1-{r}-{a}-{mode}",
                ("lifecycle" if r == "lifecycle" else "monitor") + ".elf",
            )
            assert hashlib.sha256(elf.read_bytes()).hexdigest() == row["sha256"]
        if r == "edge":
            assert len(log) == 116
            for x, y in zip(log, traces[f"{r}/{a}/default"], strict=True):
                assert (x["tx"], x["rx"]) == (y["tx"], y["rx"])
        elif r == "lifecycle":
            assert log == "SCT*W" * 6 + "PASS\n"
            if mode != "default":
                assert set(decisions[k]["guards"]) == (
                    {"book", "ready"} if mode != "auto" else set()
                )
        elif r == "pipeline":
            assert log[-1][1] == "2a"
        elif r == "sampler":
            assert len(log) == 43 and log == traces[f"{r}/{a}/default"]
        else:
            assert len(log) == dict(monitor=4, actuator=3, gateway=3, thermal=6)[r]
    assert len(rows(OUT / "paths.csv")) == 12


if __name__ == "__main__":
    if not __debug__ or not set(sys.argv[1:]) <= {"--live", "--seal"}:
        raise SystemExit("use --live or --seal, assertions required")
    validate("--live" in sys.argv)
    files = [
        p
        for root in [OUT, Path("tools/native")]
        for p in root.iterdir()
        if p.is_file() and p.name != "manifest.json"
    ]
    hashes = {
        p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in files
    }
    if "--seal" in sys.argv:
        assert "--live" in sys.argv
        (OUT / "manifest.json").write_text(
            json.dumps(hashes, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    assert read("manifest.json") == hashes
    print(
        "N1 PASS: 19 pins, 41 field mappings, 20 contracts, 238 plans, 34 boots, 12 path controls"
    )
