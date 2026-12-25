"""Read-only archive audit by default. --collect CLONE imports completed runs."""

from pathlib import Path as P
import sys, json, csv, hashlib, subprocess as sp
from observe import out, targets, sha, pairs, binary
from matrix import read, save, baseline
import verify as n5

assert __debug__
n5.D = out
pin = P("host/contract-check/evidence.tsv")


def sections():
    def sizes(f):
        with f.open("rb") as stream:
            elf = n5.board.ELFFile(stream)
            return {s.name: s.data_size for s in elf.iter_sections()}

    records = []
    for row in read(out / "sizes.csv"):
        a, role, k, m = [row[x] for x in ("arch", "role", "case", "mode")]
        sample = role == "sampler"
        phase = "sampler" if sample else "matrix"
        f = P(f"target/n6/{a}/{phase}-{k}-{m}.elf")
        old = (
            baseline
            / (f"history/{a}/{k}" if sample else f"comparison/{a}/{k}/{m}")
            / ("lifecycle.elf" if role == "lifecycle" else "monitor.elf")
        )
        assert sha(f) == row["sha256"]
        x, y = sizes(f), sizes(old)
        records.append(
            [
                a,
                role,
                k,
                m,
                *[
                    x.get(t, 0) - y.get(t, 0)
                    for t in (".text", ".rodata", ".data", ".bss")
                ],
            ]
        )
    save(
        "sections.csv",
        "arch role case mode delta_text delta_rodata delta_data delta_bss",
        records,
    )


def collect(clone, file_deltas=None):
    for a in targets:
        for group in (
            "prior",
            "observe",
            "matrix",
            "sampler",
            "negative",
            "bootmatrix",
            "bootsampler",
        ):
            assert P(f"target/n6{group}{a}.exit").read_text().strip() == "0"
    for name in (
        "arm0",
        "base0",
        "host0",
        "plat0",
        "uart",
        "attribution",
        "delivery",
        "miri0",
        "miri1",
        "miri2",
    ):
        assert (clone / "target" / f"{name}.exit").read_text().strip() == "0", name
    n5.previous(clone, file_deltas)
    history = n5.load(out.parent / "n5/images.json")
    previous = {}
    for a in targets:
        for key, c, legal in n5.candidates(a):
            if not legal:
                continue
            rec = n5.load(P("target/n5") / ("native-" + a) / (key + ".json"))
            name = "native/" + a + "/" + key
            old = history[name]
            t = rec["trace"]
            if c["role"] == "edge":
                t = [[x["path"], x["tx"], x["rx"]] for x in t]
            assert (
                old["trace_id"] == hashlib.sha256(json.dumps(t).encode()).hexdigest()
            ), name
            assert old["sizes"] == rec["sizes"] and rec["sha256"] == sha(
                P("target/n5") / a / (key + ".elf")
            ), name
            previous[name] = [rec["sha256"], rec["sizes"], old["trace_id"]]
    n5.save("previous5.json", previous)
    negative = []
    for a in targets:
        for f in sorted(P("target/n6", a).glob("negative-*.log")):
            s = f.read_text()
            lines = [
                l.strip()
                for l in s.splitlines()
                if any(
                    x in l
                    for x in (
                        "manual omission",
                        "conflicting mode",
                        "contains these features",
                        "peer conflict",
                        "inapplicable guard",
                        "unexpected flags",
                    )
                )
            ]
            assert lines, f
            negative.append([a, f.stem, lines[-1]])
    save("negative.csv", "arch case diagnostic", negative)
    n5.save(
        "checks.json",
        {
            k: [
                l.strip()
                for l in P("target/n6" + k + ".log").read_text().splitlines()
                if k == "drift" or l.startswith("test ")
            ]
            for k in ["drift", "miri", "host"]
        },
    )
    for kind in ("sizes", "decisions"):
        files = sorted(out.glob("*-*-" + kind + ".csv"))
        rows = [r for f in files for r in read(f)]
        save(kind + ".csv", " ".join(rows[0]), [list(x.values()) for x in rows])
    assert (
        sp.check_output([binary, "seal"], text=True).strip()
        == pin.read_text().splitlines()[0]
    )


def validate():
    n5.verify_prior()
    previous = n5.load(out / "previous5.json")
    history = n5.load(out.parent / "n5/images.json")
    assert len(previous) == 112
    for k, (h, s, t) in previous.items():
        assert len(h) == 64 and s == history[k]["sizes"] and t == history[k]["trace_id"]
    checks = n5.load(out / "checks.json")
    for k in ("host", "miri"):
        assert any("8 passed; 0 failed" in l for l in checks[k])
    assert checks["drift"] == [
        "clean 0",
        "changed 101 stale source or toolchain",
        "added 101 stale source or toolchain",
    ]
    assert len(read(out / "negative.csv")) == 16
    rows = read(out / "sizes.csv")
    assert len(rows) == 174
    decisions = read(out / "decisions.csv")
    assert len(decisions) == 582
    plans = n5.load(out.parent / "n1/decisions.json")
    assert len(plans) == 18
    for key, plan in plans.items():
        role, a, mode = key.split("/")
        label = {"sampler": "3", "edge": "edge", "lifecycle": "default"}[role]
        current = [
            r
            for r in decisions
            if (r["role"], r["arch"], r["mode"], r["case"]) == (role, a, mode, label)
        ]
        if role == "lifecycle" and mode == "manual":
            extra = n5.load(out / f"n1-{a}.json")
            current = extra["decisions"]
            full = next(
                r
                for r in rows
                if (r["role"], r["arch"], r["case"], r["mode"])
                == (role, a, label, "full")
            )
            assert [str(x) for x in extra["sizes"]] == [
                full[k] for k in ["file", "static_or_loaded", "msp", "task"]
            ]
        for r, d in zip(current, plan["decisions"], strict=True):
            assert r["evidence"] == "+".join(d["evidence"])
            for field in ("obligation", "owner", "location", "action", "reason"):
                assert r[field].replace("matched N6", "matched R33") == d[field], (
                    key,
                    field,
                )
        assert (
            sorted(
                r["obligation"]
                for r in current
                if r["obligation"] in ("ready", "book") and r["action"] == "keep"
            )
            == plan["guards"]
        )
    observed = set()
    for line in pin.read_text().splitlines()[1:]:
        target, pair, image, trace = line.split()
        a = {t: k for k, t in targets.items()}[target]
        p = out / f"{a}-{pair}.json"
        rec = n5.load(p)
        assert (
            rec["sha256"] == image
            and hashlib.sha256(p.read_text().encode()).hexdigest() == trace
        )
        assert (
            rec["case"] == pair and rec["arch"] == a and rec["trace"].endswith("PASS\n")
        )
        observed.add((a, pair))
    assert observed == {(a, p) for a in targets for p in pairs.values()}
    for a in targets:
        for phase in ("matrix", "sampler"):
            traces = n5.load(out / f"{phase}-{a}-uart.json")
            for h, t in traces.items():
                assert hashlib.sha256(json.dumps(t).encode()).hexdigest() == h
            for r in read(out / f"{phase}-{a}-sizes.csv"):
                assert r["trace"] in traces and r in rows
    for r in rows:
        group = [v for v in rows if all(v[k] == r[k] for k in ("case", "arch", "role"))]
        assert {v["mode"] for v in group} == {"full", "auto", "manual"}
        assert len({v["trace"] for v in group}) == 1
        if r["mode"] == "auto":
            other = next(v for v in group if v["mode"] == "manual")
            for k in ("file", "static_or_loaded", "msp", "task", "guards"):
                assert r[k] == other[k]
    assert (out / "invalidations.csv").read_text() == (
        baseline / "invalidation.csv"
    ).read_text()
    assert len(read(out / "faults.csv")) == 30 and all(
        r["full"] == r["auto"] for r in read(out / "faults.csv")
    )
    runs = read(out / "units.csv")
    assert all(r["status"] == "ok" for r in runs)
    assert [sum(r["mode"] == m for r in runs) for m in ["full", "manual", "auto"]] == [
        144,
        68,
        68,
    ]
    print(
        "PASS N6: 174 boots, 582 obligations, 126 invalidations, 280 unit runs, 8 checker Miri, 112 N5"
    )


if __name__ == "__main__":
    record = len(sys.argv) > 1
    if record:
        assert sys.argv[1] == "--collect"
        collect(P(sys.argv[2]))
        sections()
    elif (out / "sha256.json").is_file():
        # A freshly collected archive uses the live pin. Never mix its rows
        # with historical records.
        old = P("results/open-assembly/n10/historical.tsv")
        first = old.read_text().splitlines()[1].split()
        if n5.load(out / ("arm-" + first[1] + ".json"))["sha256"] == first[2]:
            pin = old
    validate()
    files = {
        p.name: hashlib.sha256(p.read_text().encode()).hexdigest()
        for p in sorted(out.iterdir())
        if p.name != "sha256.json"
    }
    if record:
        n5.save("sha256.json", files)
    assert files == n5.load(out / "sha256.json")
