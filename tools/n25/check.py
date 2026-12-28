"""Replay the N24 workload, N25 matrix and protection evidence."""

import io, gzip, json, re, subprocess as sp, sys
from pathlib import Path as P

assert __debug__
sp.run([sys.executable, "-B", "tools/n25/prepare.py"], check=True)
sys.path.insert(0, "target/n25run")
import verify
import audit25 as audit
from verify import get, out, root, emit

old = root / "n24"
base = "ed21a8281f0ca8b8f3a095e47550387164c2c6be"


def original():
    # Keep the N24 host, feature-unification and independent client oracles.
    src = P("tools/n24/check.py").read_text()
    body = src[src.index("def extras():") : src.index("        pairs = verify.get")]
    env = dict(verify=verify, out=out)
    exec(compile(body, "N24 client checks", "exec"), env)
    env["extras"]()
    assert get(out / "inline.json")["host"] == get(out / "inline.json")["miri"]
    assert len(set(get(out / "inline.json")["miri"])) == 4
    errors = get(out / "reject.json")
    assert {k: v[:2] for k, v in errors.items()} == {
        "owned": [0, ""],
        "writer": [101, "E0308"],
        "async": [101, "E0599"],
        "deferred": [101, "E0308"],
    }
    baseline = get(old / "manifest.json")
    assert baseline == json.loads(
        sp.check_output(
            ["git", "show", base + ":results/open-assembly/n24/manifest.json"]
        )
    )
    for file, h in baseline["files"].items():
        b = P(file).read_bytes()
        assert (
            verify.sha(b if file.startswith("results/") else b.replace(b"\r\n", b"\n"))
            == h
        ), file
    print(
        "PASS N24 inputs, downstream, 15 negative probes and 18 extra Miri executions"
    )


def marks(a, mode, alt, ring):
    p = out / mode / a
    sites = get(p / "sites.json")["sites"]
    assert sites == get(out / "markers" / a / "sites.json")["sites"]
    ir = gzip.decompress(
        (p / ("pipeline-alt.ll.gz" if alt else "pipeline.ll.gz")).read_bytes()
    )
    labels = sorted({sites[k.decode()] for k in re.findall(rb"\bi32 (722\d{6})\b", ir)})

    def fns(prefix):
        return {k.split(":")[-1] for k in labels if k.startswith(prefix)}

    q = "src/contracts/request.rs"
    detected = {int(k.split(":")[1]) - 1 for k in labels if k.startswith(q + ":")}
    channel = mode == "markers"
    assert detected & ring == (ring if channel else set())
    assert bool(detected - ring) == alt
    assert {"push", "pop"} <= (fns(q) if alt else fns("components/fifo/"))
    assert bool(fns("components/fifo/")) != alt
    for path in ("tickets", "transfer"):
        assert bool(fns("src/contracts/" + path + ".rs")) == channel
    core = fns("src/system/modules.rs")
    assert {"bind", "post", "receive", "remove", "process"} <= core
    async_calls = {"start", "write", "stop", "release", "signal", "dispatch"}
    assert core & async_calls == (async_calls if channel else set())
    return labels


def validate_image(raw, a, item):
    data = gzip.decompress(raw.with_suffix(".elf.gz").read_bytes())
    obj = audit.check_symbols(data, a, "pipeline")
    sizes = {k: v[2] for k, v in obj["loaded"].items()}
    assert sizes == item["sections"]
    if a == "arm":
        first = [
            sum(sizes.get(k, 0) for k in [".text", ".vectors", ".rodata", ".data"]),
            sizes[".data"] + sizes[".bss"],
        ]
    else:
        elf = audit.board.ELFFile(io.BytesIO(data))
        loads = [seg for seg in elf.iter_segments() if seg["p_type"] == "PT_LOAD"]
        first = [sum(seg[k] for seg in loads) for k in ("p_filesz", "p_memsz")]
    assert first == item["sizes"][:2], (raw, first)
    return obj


def frames(a, r, loaded):
    assert r["no_heap"] and not r["diagnostic"]
    if a == "arm":
        assert loaded[".stacks"][2] == 1040
        start = loaded[".stacks"][0] + 16
        assert r["frames"] == [["", audit.board.message(0, start).hex()], ["", "2a"]], (
            r["frames"],
            start,
        )
    else:
        assert r["frames"] == [["", "2a"]]


def pipeline():
    pairs = {}
    controls = {}
    symbols = get(out / "symbols.json")
    for a in ("arm", "ia32"):
        layout = out / ("layout-" + a)
        sizes = get(layout.with_suffix(".json"))
        assert sizes["sha"] == verify.sha(
            gzip.decompress(layout.with_suffix(".elf.gz").read_bytes())
        )
        assert [sizes[x] for x in ("circular", "shift", "ring")] == [32, 24, 8]
        cut = get(out / ("cut-" + a + ".json"))
        assert len(cut["probes"]) == 32 and set(cut["positive"]) == {"default", "shift"}
        assert all(x[".text"] != y[".text"] for x, y in cut["positive"].values())
        ring = {i for i, _, _ in cut["sites"]["src/contracts/request.rs"]}
        assert len(ring) == 3
        controls[a] = {
            mode + str(alt): marks(a, mode, alt, ring)
            for mode in ("stage", "markers")
            for alt in (True, False)
        }
        for i in range(32):
            name = f"pipeline-{i}"
            k = a + "/" + name
            normal = get(out / a / (name + ".json"))
            raw = out / ("inline-" + a) / (name + ".json")
            light = get(raw)
            assert light["key"] == normal["key"]
            flags = normal["features"]
            num = int(normal["key"].split("/")[-1])
            assert flags == [
                s
                for j, s in enumerate("dense dynamic multi shift slots".split())
                if num & (1 << j)
            ]
            if flags in ([], ["shift"]):
                before = cut["positive"]["shift" if flags else "default"][0]
                assert {k: v[2] for k, v in before.items()} == normal["sections"]
            assert light["features"] == flags + ["inline-stage"]
            loaded = validate_image(raw, a, light)
            assert (
                loaded["elf"] == light["sha256"]
                and loaded["loaded"] == cut["probes"][name]
            )
            frames(a, light, loaded["loaded"])
            frames(a, normal, symbols[k]["loaded"])
            assert normal["sizes"] == get(old / a / raw.name)["sizes"]
            key = light["key"]
            assert key not in pairs and 0 <= num < 32
            pairs[key] = dict(
                features=flags, **verify.pair(normal["sizes"], light["sizes"])
            )
        for mode in ("channel", "inline"):
            raw = out / ("opaque-" + a) / ("pipeline-" + mode + ".json")
            item = get(raw)
            obj = validate_image(raw, a, item)
            assert obj["elf"] == item["sha256"]
            frames(a, item, obj["loaded"])
            assert item["features"] == (["inline-stage"] if mode == "inline" else [])
    for side in ["arm", "inline-arm"]:
        p = out / "matched" / (side + ".json")
        x = get(p)
        assert x["meta"]["sha256"] == get(out / side / "pipeline-31.json")["sha256"]
        verify.play(p.with_suffix(".gz"), x)
    assert len(pairs) == 64
    emit("pipeline.json", pairs)
    emit("stage-sites.json", controls)
    print(
        "PASS 64 pairs, 64 protocol exclusions, 4 positive controls, 4 opaque inputs and 2 matched traces"
    )


def compare():
    for key in ("applications", "comparison", "station-comparison", "defaults"):
        before = get(old / (key + ".json"))
        after = get(
            out / ("since-n20" + ("" if key == "comparison" else "-" + key) + ".json")
        )
        assert before.keys() == after.keys()
        rows = {}
        for k, v in after.items():
            rows[k] = verify.pair(before[k]["after"], v["after"])
            if "activity" in v:
                rows[k]["activity"] = verify.pair(
                    before[k]["activity"]["after"], v["activity"]["after"]
                )
        emit(key + ".json", rows)
    prior, now = [get(p / "since-n20-scope.json") for p in (old, out)]
    assert prior["sources"].keys() == now["sources"].keys()
    scopes = {
        k: dict(before=prior[k]["after"], after=now[k]["after"])
        for k in ("framework", "foundation", "extended")
    }
    scopes["changed"] = sorted(
        k for k, v in prior["sources"].items() if now["sources"][k] != v
    )
    assert scopes["foundation"]["before"] == scopes["foundation"]["after"]
    emit("scope.json", scopes)
    runs = {
        "original": sum(get(out / "miri.json").values()),
        "n23": len(get(out / "probe.json")["miri"]),
        "fixed": len(get(out / "client.json")["miri"]),
        "dynamic": len(get(out / "client.json")["dynamic-miri"]),
        "inline": len(get(out / "inline.json")["miri"]),
    }
    assert sum(runs.values()) == 238
    emit("miri-total.json", runs)


if __name__ == "__main__":
    original()
    audit.proof()
    audit.symbols()
    pipeline()
    sp.run([sys.executable, "-B", "target/n25run/verify.py", *sys.argv[1:]], check=True)
    compare()
    verify.manifest()
    print("PASS N25 full replay")
