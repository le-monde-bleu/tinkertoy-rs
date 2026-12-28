"""Check the original regression oracles plus N24-only extension and pairing data."""

from pathlib import Path as P
import sys, subprocess as sp, json, gzip, io

assert __debug__
sp.run([sys.executable, "-B", "tools/n24/prepare.py"], check=True)
sys.path.insert(0, "target/n24run")
import verify
import audit24 as audit

root = P("results/open-assembly")
out = root / "n24"
old = root / "n22"


def extras():
    c = verify.get(out / "client.json")
    assert c["host"] == c["miri"] and len(c["miri"]) == 4
    assert c["dynamic-host"] == c["dynamic-miri"] == c["miri"]
    expected = {
        "escape": "E0597",
        "double": "E0499",
        "loan": "E0599",
        "unbound": "E0283",
        "wrong_peer": "E0277",
        "false_peer": "Sealed",
        "two_stages": "E0119",
        "one-shot": "untagged protocol requires a peer declaration",
        "draining,one-shot,drain-peer": "conflicting protocol declarations",
        "drain-peer,single-peer": "conflicting peer declarations",
        "one-shot,drain-peer,one-buffer": "E0277",
        "unified": "closed sessions have no notification queue",
    }
    for key, msg in expected.items():
        code, reason, line = c[key]
        assert code == 101 and reason == msg and msg in line
    probe = verify.get(out / "probe.json")
    assert probe["host"] == probe["miri"] and len(probe["miri"]) == 6
    for a in ["arm", "ia32"]:
        assert c[a]["rx"] == c["dynamic-" + a]["rx"] == "2a2a"
        pairs = verify.get(out / f"paired-{a}.json")
        assert set(pairs) == set(
            "pipeline sampler edge monitor actuator thermal gateway lifecycle".split()
        )
        for role, row in pairs.items():
            for version in ("22", "24"):
                record = verify.get(
                    next(
                        (root / f"n{version}" / ("defaults-" + a)).glob(
                            role + "-*.json"
                        )
                    )
                )
                assert {k: v[1] for k, v in row[version]["sections"].items()} == record[
                    "sections"
                ]
            assert row["changed"] == [
                k
                for k, v in row["22"]["sections"].items()
                if row["24"]["sections"][k] != v
            ]
            if role not in ("pipeline", "sampler", "edge"):
                assert not row["changed"]
        baseline = pairs["pipeline"]["22"]["sections"]
        assert verify.get(out / "messages.json")[a]["sections"] == {
            k: v[1] for k, v in baseline.items()
        }
    for role, offset, old_line, new_line in [
        ("edge", 1344, 186, 191),
        ("sampler", 988, 21, 29),
    ]:
        sections = []
        for v in (22, 24):
            raw = gzip.decompress(
                (root / f"n{v}/ir/{v}-ia32-{role}.elf.gz").read_bytes()
            )
            sections.append(
                audit.board.ELFFile(io.BytesIO(raw))
                .get_section_by_name(".rodata")
                .data()
                .replace(f"defaults{v}-".encode(), b"defaultsXX-")
            )
        assert [
            (i, x, y) for i, (x, y) in enumerate(zip(*sections, strict=True)) if x != y
        ] == [(offset, old_line, new_line)]
    for n in range(6):
        for v in (22, 24):
            f = out / f"repeat/{v}-{n}.json"
            data = verify.get(f)
            assert (
                data["meta"]["sha256"]
                == verify.get(root / f"n{v}/defaults-arm/thermal-0.json")["sha256"]
            )
            verify.play(f.with_suffix(".gz"), data)
    print(
        "PASS external dual client, 12 expected failures, 14 additional Miri executions, 16 pairs and 12 repeated traces"
    )


def compare():
    baseline = verify.get(old / "manifest.json")
    assert (
        json.loads(
            sp.check_output(
                [
                    "git",
                    "show",
                    "1cc5ddafbd2e625eccaa2f04e23c44f04c2561c0:results/open-assembly/n22/manifest.json",
                ]
            )
        )
        == baseline
    )
    for file, h in baseline["files"].items():
        b = P(file).read_bytes()
        assert (
            verify.sha(b if file.startswith("results/") else b.replace(b"\r\n", b"\n"))
            == h
        ), file
    for key in ("applications", "comparison", "station-comparison", "defaults"):
        before = verify.get(old / (key + ".json"))
        after = verify.get(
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
        verify.emit(key + ".json", rows)
    prior, now = [verify.get(p / "since-n20-scope.json") for p in (old, out)]
    assert prior["sources"].keys() == now["sources"].keys()
    scopes = {
        k: dict(before=prior[k]["after"], after=now[k]["after"])
        for k in ("framework", "foundation", "extended")
    }
    scopes["changed"] = sorted(
        k for k, v in prior["sources"].items() if now["sources"][k] != v
    )
    assert scopes["foundation"]["before"] == scopes["foundation"]["after"]
    verify.emit("scope.json", scopes)
    m = verify.get(out / "miri.json")
    assert sum(m.values()) == 220
    c = verify.get(out / "client.json")
    runs = {
        "original": sum(m.values()),
        "n23": len(verify.get(out / "probe.json")["miri"]),
        "fixed": len(c["miri"]),
        "dynamic": len(c["dynamic-miri"]),
    }
    assert sum(runs.values()) == 234
    verify.emit("miri-total.json", runs)
    print("PASS N22 source manifest, scope and resource deltas")


extras()
audit.proof()
audit.symbols()
sp.run([sys.executable, "-B", "target/n24run/verify.py", *sys.argv[1:]], check=True)
compare()
verify.manifest()
print("PASS N24 full replay")
