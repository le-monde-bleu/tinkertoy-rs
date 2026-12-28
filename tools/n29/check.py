"""Recompute N29 results and all baseline, exclusion, mutation and regression checks."""

import subprocess as sp, sys, json, gzip, tempfile, hashlib
from pathlib import Path as P

assert __debug__
sp.run([sys.executable, "-B", "tools/n29/prepare.py"], check=True)
sys.path.insert(0, "target/n29run")
s = P("target/n29run/check28.py").read_text().rsplit('if __name__ == "__main__":', 1)[0]
exec(compile(s, "N28 regression", "exec"))
import relations as rel
import factors


def archived(folder, a, name, row, kind):
    key = a + "-" + name

    def unzip(suffix):
        return gzip.decompress((out / folder / (key + suffix + ".gz")).read_bytes())

    data = unzip(".elf")
    ir = unzip(".ll")
    assert hashlib.sha256(ir).hexdigest() == row["ir"]
    obj = audit.check_symbols(data, a, kind)
    assert obj["elf"] == row["sha"] and obj["loaded"] == row["loaded"]
    assert b"target triple" in ir and b"define " in ir
    with tempfile.TemporaryDirectory() as d:
        f = P(d) / "monitor.elf"
        f.write_bytes(data)
        if a == "arm":
            f.with_suffix(".ram").write_bytes(unzip(".ram"))
        assert rel.m.measure(f, a) == row["sizes"], key
    counts = factors.stats(data, ir)
    if kind == "pipeline":
        assert counts == row["stats"]
        frames(
            a, dict(frames=row["frames"], no_heap=True, diagnostic=None), obj["loaded"]
        )
    else:
        assert row["pairs"] == rel.inputs(name)
        if a == "arm":
            for k in ["host", "miri"]:
                assert row[k].startswith("test result: ok. 1 passed; 0 failed;"), (
                    key,
                    k,
                )
    return dict(
        sizes=row["sizes"], **{k: v for k, v in counts.items() if k != "fmt_functions"}
    )


def trials():
    report = {}
    for a in ("arm", "ia32"):
        for folder, names, kind in [
            ("factors", factors.cases, "pipeline"),
            (
                "rollback",
                ["stock", "block", "rollback", "inline", "joined"],
                "pipeline",
            ),
            ("relations", rel.modes, "mixed"),
            ("layout", ["reference", "packed", "unroll", "combined"], "mixed"),
        ]:
            rows = get(out / folder / (a + ".json"))
            assert set(rows) == set(names), (folder, a)
            group = report[a + "/" + folder] = {}
            for n, row in rows.items():
                group[n] = archived(folder, a, n, row, kind)
                if a == "arm":
                    trace = out / "trial-traces" / (folder + "-" + n + ".json")
                    record = get(trace)
                    assert record["meta"]["sha256"] == row["sha"]
                    verify.play(trace.with_suffix(".gz"), record)
                    group[n]["active"] = [
                        record["active"][k] for k in ("kernel", "user", "joint")
                    ]
                if folder == "factors":
                    assert row["flags"] == names[n]
                if folder == "relations":
                    probes = row["probes"]
                    if n == "full":
                        assert probes.keys() == rel.sites.keys()
                        assert all(
                            p[".text"] != row["loaded"][".text"]
                            for p in probes.values()
                        )
                    elif n in rel.absent:
                        assert probes == {rel.absent[n]: row["loaded"]}
                    else:
                        assert not probes
            if folder == "factors":
                for k, b in [
                    ("current", "n28"),
                    ("inline", "inline-old"),
                    ("dynamic", "dynamic-old"),
                ]:
                    assert group[k]["sizes"][0] < group[b]["sizes"][0]
                assert group["current"]["fmt"] == group["inline"]["fmt"] == 0
                assert group["fmt-tasks"]["fmt"] > 0
            if folder == "rollback":
                assert rows["stock"]["loaded"] != rows["block"]["loaded"]
    emit("attribution.json", report)
    print(
        "PASS pairs, same-file positive and negative controls, layout and central comparisons"
    )


def path_checks():
    from paths import analyze

    rows = get(out / "paths/records.json")
    effects = {}
    for name, reference in [("debug", "log"), ("plain", "plain")]:

        def load(k):
            return gzip.decompress((out / (k + ".elf.gz")).read_bytes())

        x = analyze(load("mixed/ia32-" + reference))
        y = analyze(load("relations/ia32-" + name))
        diff = y["path_bytes"] - x["path_bytes"]
        assert diff > 0 and diff == y["rodata"] - x["rodata"] and x["text"] == y["text"]
        for label in ["near", "longer-scratch-directory"]:
            key = name + "-" + label
            elf = load("paths/" + key)
            r = rows[key]
            obj = audit.check_symbols(elf, "ia32", "mixed")
            assert obj["loaded"] == r["loaded"] and obj["elf"] == r["sha"]
            assert r["pairs"] == rel.inputs(name)
            z = analyze(elf)
            assert (
                z == r["details"]
                and z["paths"] == 0
                and z["mapped"] == x["paths"] == y["paths"]
            )
            assert z["text"] == x["text"]
            assert r["loaded"] == rows[name + "-near"]["loaded"]
            with tempfile.TemporaryDirectory() as d:
                f = P(d) / "node"
                f.write_bytes(elf)
                assert rel.m.measure(f, "ia32") == r["sizes"]
        effects[name] = dict(external=x, scratch=y, delta=diff, remapped=z)
    emit("path-effects.json", effects)


def module_map():
    layout = {
        name: {k: v[k]["paths"] for k in ("positive", "alternative") if k in v}
        for name, v in get(out / "audit.json").items()
    }
    for a in ["arm", "ia32"]:
        layout[a + "/pipeline-inline"] = {
            "kept": ["Inbox", "Tasks", "Step"],
            "excluded": [
                "Sampler.start",
                "Sampler.write",
                "Sampler.stop",
                "Sampler.release",
                "Sampler.signal",
                "Sampler.dispatch",
            ],
            "evidence": "cut-" + a + ".json",
        }
        layout[a + "/edge-closed"] = {
            "kept": ["ClosedSession", "Session.try_consume"],
            "excluded": ["WithQueue", "Lane"],
            "evidence": "prune-" + a + ".json",
        }
        for mode in rel.modes:
            omit = rel.absent.get(mode)
            layout[a + "/mixed-" + mode] = {
                "kept": [k for k in rel.sites if k != omit]
                + (["Q+ pool and gate"] if mode == "central" else []),
                "excluded": [omit] if omit else [],
                "evidence": "relations/" + a + ".json",
            }
    emit(
        "module-map.json",
        dict(mapping=layout, anchors={k: list(v) for k, v in rel.sites.items()}),
    )


def matching():
    results = {}
    n22 = root / "n22"
    frozen = get(n22 / "manifest.json")["files"]
    for a in ("arm", "ia32"):
        for f in sorted((out / a).glob("*.json")):
            original = n22 / a / f.name
            assert verify.sha(original.read_bytes()) == frozen[original.as_posix()]
            v0, v1, v2 = map(get, [original, old / a / f.name, f])
            assert all(
                v0[k] == v1[k] == v2[k] for k in ("features", "key", "result", "role")
            )
            if "sizes" not in v0:
                continue
            k = a + "/" + f.stem
            results[k] = {
                "n22": v0["sizes"],
                "explicit": verify.pair(v1["sizes"], v2["sizes"]),
            }
            if v0["role"] in ("pipeline", "edge"):
                folder = ("inline-" if v0["role"] == "pipeline" else "close-") + a
                path = out / folder / f.name
                if "sizes" in get(path):
                    results[k]["light"] = verify.pair(
                        get(old / folder / f.name)["sizes"], get(path)["sizes"]
                    )
    assert len(results) == 222
    emit("series.json", results)
    print("PASS 222 N22/N28/N29 recipes")


if __name__ == "__main__":
    original()
    host()
    historical()
    cases28()
    new_probes()
    trials()
    edge_tests()
    audit.proof()
    audit.symbols()
    pipeline()
    matching()
    path_checks()
    module_map()
    sp.run([sys.executable, "-B", "target/n29run/verify.py", *sys.argv[1:]], check=True)
    compare()
    verify.manifest()
    assert get(out / "manifest.json")["base"] == base
    print("PASS N29 full replay")
