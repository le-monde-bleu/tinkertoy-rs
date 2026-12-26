"""Read-only handoff, hardware trace, compatibility and resource checks."""

from collections import Counter
import csv, gzip, io, sys, json, zipfile, hashlib
from receive import P, out, check, roles, digest, sums

sys.path[:0] = ["tools/n15", "tools/n12", "tools/n10", "tools/n5"]
from pairs import summary
import observe as obs
import n5.verify as n5

assert __debug__
record = "--record" in sys.argv
load = lambda p: json.loads((out / p).read_bytes())


def emit(path, data):
    b = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    if record:
        (out / path).write_bytes(b)
    assert (out / path).read_bytes() == b, path


def isolated():
    manifest = load("handoff.json")
    assert set(manifest) == {
        p + "/" + a for a in ("arm", "ia32") for p in ("n8", "open", "client")
    } | {"compat/ia32"}
    assert len({v["compiler"] for v in manifest.values()}) == 1
    sym = load("symbols.json")
    with zipfile.ZipFile(out / "isolation.zip") as z:
        assert not any(n.endswith(".elf") for n in z.namelist())
        for key, data in manifest.items():
            phase, arch = key.split("/")
            read = lambda k: z.read(key + "/" + k)
            assert check(phase, arch, read) == data
            assert (
                data["source"]
                == manifest[("open" if phase == "compat" else phase) + "/arm"]["source"]
            )
            if phase == "client":
                hashes = sums(read("source.sha").decode())
                package = json.loads(
                    (out.parent / f"n15/external-{arch}/package.json").read_bytes()
                )
                assert set(hashes) == {"kit/" + k for k in package} | {
                    "client/" + k for k in load("../n15/regression/downstream.json")
                }
            if phase == "open":
                for line in read("decisions").decode().splitlines():
                    assert (
                        line.split()[2]
                        == load("scope.json")["versions"]["linux"]["scope"]
                    )
            for name, row in data["images"].items():
                item = sym[key + "/" + name]
                assert item["sha"] == row["sha"] and not item["heap"]
                if phase == "client":
                    water = not name.startswith(("meter", "alarm", "fifo"))
                    assert item["water"] == water
                    assert item["worker"] == (water and name != "event")
    assert len(sym) == 81
    print(
        "PASS source and compiler inventories, 81 Cargo builds, 2 expected rejections"
    )
    return manifest


def behavior(v, a, k, phase):
    frames = v["frames"]
    if phase == "client":
        assert (
            frames
            == load("../n15/external-" + a + "/" + k.replace(",", "-") + ".json")[
                "frames"
            ]
        )
    elif k.startswith("contract-"):
        assert frames == obs.history(obs.levels, False)
    else:
        case = load("../n15/defaults.json")[a + "/" + k]["case"]
        reference = load(f"../n15/{a}/{k}-{case}.json")["frames"]
        if k == "edge":
            old = load("../../native/n5/images.json")["native/" + a + "/edge-" + case]
            cfg = old["config"]
            triples = lambda log: [[f["path"], f["tx"], f["rx"]] for f in log]
            assert n5.semantic(cfg, triples(frames), a, v["base"]) == n5.semantic(
                cfg, load("../../native/n5/uart.json")[old["trace_id"]], a, old["base"]
            )
        elif k in ("monitor", "actuator", "thermal") or k == "pipeline" and a == "arm":
            assert (
                frames[0][1][:8] == reference[0][1][:8] and frames[1:] == reference[1:]
            )
        else:
            assert frames == reference


def machine(manifest):
    table = {}
    for key, data in manifest.items():
        phase, a = key.split("/")
        for name, image in data["images"].items():
            if name.endswith("-repeat"):
                continue
            stem = f"machine/{phase}-{a}-{name}"
            v = load(stem + ".json")
            assert v["sha"] == image["sha"]
            behavior(v, a, name, phase)
            sizes = v["sizes"]
            if a == "arm" and not name.startswith(("meter", "alarm", "fifo")):
                raw = gzip.decompress((out / (stem + ".gz")).read_bytes())
                assert v["meta"]["sha256"] == v["sha"]
                assert obs.ar.replay(v["meta"], raw) == v["active"]
                if phase == "client":
                    assert obs.sequence(v["meta"], raw) == [0] + (
                        [] if name == "event" else [1, 0] * 6
                    )
            if a == "ia32":
                assert [sum(seg[j] for seg in v["loads"]) for j in (1, 2)] == sizes[:2]
            table[key + "/" + name] = dict(
                sizes=sizes,
                joint=v.get("active", {}).get("joint"),
                sections=v["sections"],
                build_ns=image["ns"],
            )
    assert len(table) == 72
    for role in roles:
        left, right = [table[p + "/arm/" + role] for p in ["n8", "open"]]
        assert left["sizes"] == right["sizes"] and left["joint"] == right["joint"]
        assert left["sections"][".stacks"] == right["sections"][".stacks"]
        first, third, last = [
            table[p + "/ia32/" + role] for p in ["n8", "compat", "open"]
        ]
        assert first["sizes"] == third["sizes"]
        assert first["sections"] == third["sections"]
        x, y = first["sections"], last["sections"]
        assert {k for k in x if x[k] != y[k]} == {".rodata"}
    for a in ["arm", "ia32"]:
        assert (
            len(
                {
                    tuple(table["open/" + a + "/contract-" + m]["sizes"])
                    for m in ("auto", "manual", "full")
                }
            )
            == 1
        )
    emit("resources.json", table)
    print(
        "PASS 72 detached executions, stack replays and matching legacy entry control"
    )


def windows():
    with zipfile.ZipFile(out / "regression.zip") as z:
        read = lambda k: json.loads(z.read(k))
        assert not any(k.endswith((".elf", ".exe", ".dll")) for k in z.namelist())
        for file, h in read("manifest.json")["files"].items():
            assert digest(z.read(file)) == h, file
        w = read("regression/jobs.json")
        assert w["revision"].startswith("552f2a6") and not any(w["exits"].values())
        exits = read("regression/n14-replay/regression/exits.json")
        assert len(exits) == 38 and not any(exits.values())
        cases = list(csv.DictReader(io.StringIO(z.read("coverage.csv").decode())))
        assert len(cases) == 238 and sum(c["result"] == "boot" for c in cases) == 222
        for key, n in {
            "units": 280,
            "invalidations": 126,
            "faults": 30,
            "decisions": 582,
            "regression": 59,
        }.items():
            rows = list(
                csv.DictReader(io.StringIO(z.read("matrix/" + key + ".csv").decode()))
            )
            assert len(rows) == n, (key, len(rows))
            if key == "regression":
                assert len({r["group"] for r in rows}) == 18 and all(
                    r["exit"] == "0" for r in rows
                )
            elif key == "units":
                assert Counter(r["mode"] for r in rows) == dict(
                    full=144, auto=68, manual=68
                )
                assert all(r["status"] == "ok" for r in rows)
            elif key == "invalidations":
                assert all(r["contract"] == r["manual"] for r in rows)
            elif key == "faults":
                assert all(r["auto"] == r["full"] for r in rows)
                assert sum(r["auto"] == "failed" for r in rows) == 8
        for k, v in load("checker.json").items():
            a, mode = k.split("/")
            assert len(v["ns"]) == 11 and min(v["ns"]) > 0
            assert (
                v["decision"].split()[2]
                == load("scope.json")["versions"]["windows"]["scope"]
            )
            assert (
                "ready=omit:reviewed" if mode == "auto" else "ready=keep:explicit"
            ) in v["decision"]
            assert {"edge", "instance", "other_target", "stale"} <= read(
                "regression/n14/" + a + "-drift.json"
            ).keys()
        for a in ("arm", "ia32"):
            for key in ("edge", "held"):
                data = read(f"pairs-{a}-{key}.json")
                assert summary(data["pairs_ns"]) == data["stats_ns"]
        for name in ("direct", "held,queue,pool,stats"):
            assert (
                len(
                    [
                        s
                        for s in read("regression/miri-" + name + ".json")
                        if s.endswith("... ok")
                    ]
                )
                == 4
            )
    print(
        "PASS 238 historical mappings, 38 external boots, 2 renamed, Miri and contract matrix"
    )


if __name__ == "__main__":
    handoff = isolated()
    machine(handoff)
    if "--machine" in sys.argv:
        sys.exit(0)
    windows()
    for a in ("arm", "ia32"):
        for case in ("held", "edge"):
            times = load(f"{a}-{case}.json")
            pair = (
                [("client", "held"), ("client", "held,queue,pool")]
                if case == "held"
                else [("n8", "edge"), ("open", "edge")]
            )
            assert times["sha256"] == [
                handoff[p + "/" + a]["images"][k]["sha"] for p, k in pair
            ]
            assert summary(times["pairs_ns"]) == times["stats_ns"]
    scale = load("scope.json")
    assert scale["n8"]["totals"]["lines"] == 9476 and scale["envelope"] == 10423
    assert (
        scale["versions"]["linux"]["inputs"] == scale["versions"]["windows"]["inputs"]
    )
    assert scale["versions"]["linux"]["scope"] != scale["versions"]["windows"]["scope"]
    with zipfile.ZipFile(out / "regression.zip") as z:
        times = {}
        for a in ("arm", "ia32"):
            for case in ("edge", "held"):
                key = f"{a}-{case}"
                times["isolated/" + key] = load(key + ".json")["stats_ns"]
                times["windows/" + key] = json.loads(z.read("pairs-" + key + ".json"))[
                    "stats_ns"
                ]
        counts = {
            name: sum(
                len(v["images"])
                for key, v in handoff.items()
                if key.startswith(name + "/")
            )
            for name in ("n8", "open", "client", "compat")
        }
        result = load("resources.json")
        deltas = {}
        for a in ("arm", "ia32"):
            for k in roles:
                left, right = [
                    result[f"{prefix}/{a}/{k}"]["sizes"] for prefix in ("n8", "open")
                ]
                deltas[a + "/" + k] = [
                    y - x if isinstance(x, int) else None for x, y in zip(left, right)
                ]
        emit(
            "summary.json",
            dict(
                revision=json.loads(z.read("regression/jobs.json"))["revision"],
                baseline="f0f9c7a2eb5887b6dd91466b1f09bbb675dbe208",
                verdict=dict(
                    isolation="pass",
                    assembly="pass for new entry, legacy role adapters retained",
                    contracts="pass within tested scope",
                    cost="partial",
                ),
                limitations=[
                    "runtime source growth",
                    "target useful instruction counts unavailable",
                    "IA-32 active stack unavailable",
                    "no physical timing",
                ],
                isolated_builds=counts,
                isolated_runs=len(result),
                defaults_delta_bytes=deltas,
                source={k: scale[k]["totals"] for k in ("n8", "open")},
                timing_ns=times,
            ),
        )
    emit(
        "manifest.json",
        dict(
            files={
                p.relative_to(out).as_posix(): digest(p.read_bytes())
                for p in out.rglob("*")
                if p.is_file() and p != out / "manifest.json"
            },
            scripts={
                p.name: digest(p.read_bytes().replace(b"\r\n", b"\n"))
                for p in P("tools/n16").iterdir()
                if p.is_file()
            },
        ),
    )
    print("PASS N16 timing pairs, scope and immutable result index")
