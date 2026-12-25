"""Recompute N14 results. --record additionally needs live compiler and test outputs."""

import csv, gzip, hashlib, io, json, re, subprocess as sp, sys, tomllib
from pathlib import Path as P

sys.path[:0] = ["tools/n12", ".emu"]
import observe as obs
from elftools.elf.elffile import ELFFile

assert __debug__ and sys.argv[1:] in ([], ["--record"])
record = bool(sys.argv[1:])
out = P("results/open-assembly/n14")
legacy = out / "legacy"
root = out.parent
baseline = "76f1dc65214330b4c201b433892ad33cfeb75f7a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def norm(p):
    return p.read_bytes().replace(b"\r\n", b"\n")


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def check(name, values):
    if isinstance(values, list):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(values)
        text = buf.getvalue()
    else:
        text = json.dumps(values, sort_keys=True, indent=2) + "\n"
    p = out / name
    if record:
        p.write_text(text, newline="\n")
    assert p.read_bytes() == text.encode(), name


def before(f):
    return sp.check_output(["git", "show", baseline + ":" + f], text=True)


def load(a, name):
    return read(out / f"{a}-{name}.json")


def run_status():
    names = "checker ready matrixarm matrixia32 recheck same reviewarm reviewia32 runarm runia32 driftarm driftia32 pin fullarm fullia32 contracts".split()
    if record:
        data = {name: int(P(f"target/n14/{name}.exit").read_text()) for name in names}
        for name in ("ready", "checker"):
            lines = P(f"target/n14/{name}.log").read_text(errors="replace").splitlines()
            data[name + "_tests"] = [
                l.strip()
                for l in lines
                if re.match(r"^test [\w:]+ .*ok$", l)
                or l.startswith(("clean ", "changed ", "added "))
            ]
        check("tests.json", data)
    data = read(out / "tests.json")
    assert all(data[n] == 0 for n in names)
    assert data["ready_tests"] == ["test linked_fifo ... ok"] * 2
    c = data["checker_tests"]
    assert (
        len(c) == 19
        and sorted(c[:8]) == sorted(c[8:16])
        and c[-3:]
        == [
            "clean 0",
            "changed 101 stale source or toolchain",
            "added 101 stale source or toolchain",
        ]
    )


def old_matrix():
    prior = P("results/native/n6")
    pins = P("host/contract-check/evidence.tsv")
    assert norm(pins) == norm(legacy / "observed.tsv")
    for line in pins.read_text().splitlines()[1:]:
        target, pair, elf, trace = line.split()
        a = "arm" if target.startswith("thumb") else "ia32"
        file = legacy / f"{a}-{pair}.json"
        assert (
            sha(norm(file)) == trace
            and read(file)["sha256"] == elf
            and read(file)["trace"].endswith("PASS\n")
        )
    for kind, n in [("units", 280), ("invalidations", 126), ("faults", 30)]:
        r = rows(legacy / (kind + ".csv"))
        assert len(r) == n and r == rows(prior / (kind + ".csv"))
    controls = read(out / "same-path.json")
    assert len(controls["current"]) == 8 and controls["current"] == controls["76f1dc6"]

    def gather(name):
        return [v for p in sorted(legacy.glob("*-" + name + ".csv")) for v in rows(p)]

    d = gather("decisions")
    assert d == rows(prior / "decisions.csv") and len(d) == 582
    plans = read(P("results/native/n1/decisions.json"))
    assert len(plans) == 18
    for key, plan in plans.items():
        role, a, mode = key.split("/")
        case = {"edge": "edge", "sampler": "3", "lifecycle": "default"}[role]
        actual = [
            r
            for r in d
            if (r["role"], r["arch"], r["mode"], r["case"]) == (role, a, mode, case)
        ]
        if role == "lifecycle" and mode == "manual":
            actual = read(legacy / f"n1-{a}.json")["decisions"]
        for r, x in zip(actual, plan["decisions"], strict=True):
            assert r["evidence"] == "+".join(x["evidence"])
            for field in ("obligation", "owner", "location", "action", "reason"):
                assert r[field].replace("matched N6", "matched R33") == x[field]
        assert (
            sorted(
                r["obligation"]
                for r in actual
                if r["obligation"] in ("ready", "book") and r["action"] == "keep"
            )
            == plan["guards"]
        )
    negatives = rows(prior / "negative.csv")
    assert len(negatives) == 16
    if record:
        for r in negatives:
            assert r["diagnostic"] in (
                P("target/n6") / r["arch"] / (r["case"] + ".log")
            ).read_text(errors="replace")
    check("negative.csv", [list(negatives[0])] + [list(x.values()) for x in negatives])
    summary = [
        [
            "arch",
            "role",
            "case",
            "mode",
            "file_delta",
            "static_or_loaded_delta",
            "trace_comparison",
        ]
    ]
    sizes = gather("sizes")
    assert len(sizes) == 174
    for r, b in zip(sizes, rows(prior / "sizes.csv"), strict=True):
        keys = "arch role case mode features guards msp task".split()
        assert all(r[k] == b[k] for k in keys)
        a, role, case, mode = [r[k] for k in keys[:4]]
        phase = "sampler" if role == "sampler" else "matrix"
        if record:
            assert (
                sha((P("target/n6") / a / f"{phase}-{case}-{mode}.elf").read_bytes())
                == r["sha256"]
            )

        def trace(folder, row):
            t = read(folder / f"{phase}-{a}-uart.json")[row["trace"]]
            assert sha(json.dumps(t).encode()) == row["trace"]
            return t

        x, y = trace(legacy, r), trace(prior, b)
        status = "identical"
        if x != y:
            assert (a, role) == ("ia32", "edge")
            status = "stack relocation"
            for (path, tx, rx), (path0, tx0, rx0) in zip(x, y, strict=True):
                assert (path, tx) == (path0, tx0)
                for j in range(0, len(rx0), 8):
                    v, w = [
                        int.from_bytes(bytes.fromhex(k[j : j + 8]), "little")
                        for k in (rx, rx0)
                    ]
                    assert v == w or (w in (0x108CF4, 0x108CA4) and v == w - 16), (
                        hex(v),
                        hex(w),
                    )
                assert len(rx) == len(rx0)
        for v in sizes:
            if (v["arch"], v["role"], v["case"]) == (a, role, case):
                assert v["trace"] == r["trace"]
                if v["mode"] != "full" and mode != "full":
                    assert all(
                        v[k] == r[k]
                        for k in ("file", "static_or_loaded", "msp", "task", "guards")
                    )
        summary.append(
            [
                a,
                role,
                case,
                mode,
                *[int(r[k]) - int(b[k]) for k in ("file", "static_or_loaded")],
                status,
            ]
        )
    check("legacy-deltas.csv", summary)
    print(
        "PASS legacy 18 plans, 174 boots, 582 decisions, 126 invalidations, 30 faults, 280 units",
        flush=True,
    )


old_matrix()


def images():
    compiler = out / "rustc.txt"
    if record:
        compiler.write_bytes(sp.check_output(["rustc", "-Vv"]))
    inputs = load("arm", "inputs")
    assert inputs == load("ia32", "inputs")
    src = (
        P("host/contract-check/open.rs")
        .read_text()
        .split('const INPUTS: &str = "')[1]
        .split('"')[0]
        .split()
    )
    actual = {
        f.as_posix(): sha(norm(f))
        for item in map(P, src)
        for f in ([item] if item.is_file() else item.rglob("*"))
        if f.is_file() and "target" not in f.parts
    }
    assert inputs == actual
    scope = sha(
        compiler.read_bytes()
        + "".join(f"{h} {k}\n" for k, h in sorted(inputs.items())).encode()
    )
    pins = P("host/contract-check/open.tsv").read_text().splitlines()
    assert len(pins) == 2
    sizes = [
        [
            "arch",
            "mode",
            "file",
            "static_or_loaded",
            "msp",
            "task",
            "joint",
            "delta_file",
            "delta_static_or_loaded",
            "delta_msp",
            "delta_task",
            "delta_joint",
        ]
    ]

    def vals(v):
        return v["sizes"] + [v.get("active", {}).get("joint", "")]

    def append(a, mode, x, b):
        sizes.append(
            [
                a,
                mode,
                *vals(x),
                *[v - w if v != "" else "" for v, w in zip(vals(x), vals(b))],
            ]
        )

    for a, t in obs.targets.items():
        group = load(a, "images")
        base = group["full"]
        assert set(group) == set("default full auto manual manual,ready".split())
        review = load(a, "review")
        assert (
            review["sha"] == base["sha"] and "ready=keep:unmatched" in review["report"]
        )
        target, key, h, edge, *_ = review["report"].split()
        assert (
            t == target
            and scope == h
            and key == sha(f"{edge} {target} {scope}".encode())
        )
        receipt = norm(P("host/contract-check/review") / (t + ".txt"))
        assert receipt.decode().splitlines() == [
            key,
            edge,
            "full-elf " + review["sha"],
            "review " + sha((out / f"{a}-review.json").read_bytes()),
        ]
        assert f"{t} {key} {sha(receipt)}" in pins
        for m, v in {"review": review, **group}.items():
            fast = m in ("auto", "manual")
            assert v["report"].split()[:4] == [target, key, scope, edge]
            assert ("CheckedReady" not in v["binding"]) == fast
            assert v["report"].split()[4:] == [
                "ready="
                + (
                    "omit:reviewed"
                    if fast
                    else "keep:unmatched" if m == "review" else "keep:explicit"
                ),
                "book=keep:unproved",
                "frame=keep:port",
                "retire=keep:live",
                "delivery=keep:async",
            ]
            assert vals(v) == vals(group["auto"] if fast else base)
            assert v["history"] == obs.history(obs.levels, False)
            if a == "arm":
                name = "review-full" if m == "review" else "run-" + m.replace(",", "-")
                raw = gzip.decompress((out / f"n12-arm-n14-{name}.gz").read_bytes())
                assert (
                    v["meta"]["sha256"] == v["sha"]
                    and obs.ar.replay(v["meta"], raw) == v["active"]
                )
                causes = []
                assert (
                    obs.sequence(v["meta"], raw, causes)
                    == v["switches"]
                    == [0] + [1, 0] * 6
                    and causes == [11] * 12
                )
                assert (
                    v["active"]["exception_entries"]["22"] >= 6
                    and v["sections"][".stacks"] == 2080
                )
            else:
                frames(v)
            append(a, m, v, base)
        wrap = load(a, "wrap")
        assert wrap["sha"] == group["auto"]["sha"] and wrap["history"] == obs.history(
            obs.levels * 43, False
        )
        if a == "ia32":
            frames(wrap)
        old = read(root / "n13" / (a + "-images.json"))
        fresh = read(root / "n14-full" / (a + "-images.json"))
        assert old.keys() == fresh.keys()
        for mode, v in fresh.items():
            assert v["history"] == old[mode]["history"]
            append(a, "N13 replay " + mode, v, old[mode])
        append(a, "full vs N13", base, old["held,managed"])
        append(a, "auto vs N13", group["auto"], old["held,managed"])
        if record:

            def elf(m):
                f = P(f"target/n12-{a}-n14-run-{m}/monitor.elf")
                assert sha(f.read_bytes()) == group[m]["sha"]
                with f.open("rb") as stream:
                    return {
                        s.name: (s["sh_addr"], s.data())
                        for s in ELFFile(stream).iter_sections()
                        if s.data_size
                    }

            x, y = elf("auto"), elf("manual")
            assert x.keys() == y.keys()
            diff = {}
            for k, (addr, b) in x.items():
                w = y[k][1]
                assert addr == y[k][0] and len(b) == len(w)
                changes = [i for i in range(len(w)) if b[i] != w[i]]
                diff[k] = dict(automatic=sha(b), manual=sha(w), changed=len(changes))
                if k == ".text" and changes:
                    lo = x[".rodata"][0]

                    def ref(z, i):
                        pos = int.from_bytes(z[i : i + 4], "little") - lo
                        assert 0 <= pos < len(x[".rodata"][1])
                        return pos

                    diff[k]["rodata_offsets"] = [
                        [i, ref(b, i), ref(w, i)] for i in changes
                    ]
            check(a + "-sections.json", diff)
        changes = read(out / (a + "-sections.json"))
        assert all(
            v["changed"] == 0
            for k, v in changes.items()
            if k not in (".strtab", ".text", ".rodata")
        )
        assert changes[".text"]["changed"] == len(
            changes[".text"].get("rodata_offsets", [])
        )
    check("sizes.csv", sizes)
    print(
        "PASS reviewed binding and 5 modes on both ports, ELF, serial, frames and stack"
    )


def frames(v):
    it = iter(v["ia32_frames"])
    for i, (tx, rx) in enumerate(v["history"]):
        data = bytes.fromhex(rx)
        for b in data:
            item = next(it)
            fs = item["frames"]
            assert item["byte"] == b and any(
                f["slot"] == 0 and f["eax"] == 4 for f in fs
            )
            assert [f["eax"] for f in fs if f["slot"] == 1] == (
                [((data[0] & 1) << 31) | ((int(tx, 16) + 1) << 24) | (i << 8) | data[0]]
                if i
                else []
            )
    assert next(it, None) is None


images()

repeats = read(out / "stack.json")
assert set(repeats) == {"full", "auto", "held,stats"}
for m, group in repeats.items():
    old = m == "held,stats"
    original = (
        read(root / "n14-full/arm-images.json")[m] if old else load("arm", "images")[m]
    )
    name = "n13-held-stats" if old else "n14-run-" + m
    assert len(group) == 3
    for i, v in enumerate(group):
        raw = gzip.decompress((out / f"n12-arm-n14-repeat-{name}-{i}.gz").read_bytes())
        assert obs.ar.replay(v["meta"], raw) == v["active"]
        assert v["sha"] == v["meta"]["sha256"] == original["sha"]
        assert v["history"] == original["history"] and v["sizes"] == original["sizes"]
        assert obs.sequence(v["meta"], raw) == original["switches"]
run_status()
for a in obs.targets:
    data = load(a, "drift")
    assert set(data) == set(
        "hot edge instance capacity same_package add remove lock missing duplicate stale other_target manual,auto auto,ready cfg".split()
    )
    assert data["hot"]["report"] == load(a, "images")["auto"]["report"]
    for k, case in data.items():
        if k == "hot":
            continue
        if isinstance(case, list):
            kept, bad = case
            assert (
                "ready=keep:unmatched" in kept["report"]
                and "CheckedReady" in kept["binding"]
            )
            assert bad == dict(exit=101, reason="manual omission lacks proof")
            if k in "edge instance capacity same_package add remove lock".split():
                assert kept["report"].split()[1] != data["hot"]["report"].split()[1]
        else:
            assert case["exit"] == 101 and case["reason"] in [
                "invalid mode",
                "unexpected manual set",
                "unexpected flags",
            ]


def metrics(lines):
    live = [
        l.strip()
        for l in lines.splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]
    return {
        name: sum(bool(re.search(pattern, l)) for l in live)
        for name, pattern in dict(
            lines=".",
            methods=r"^pub fn ",
            cfg=r"^#\[cfg\(",
            traits=r"\bpub\s+trait\b",
            unsafe=r"\bunsafe\b",
            asm=r"\b(?:global_)?asm!",
            macros="macro_rules!",
        ).items()
    }


delta = {}
for p in [
    "components/protection/src/lib.rs",
    "host/contract-check/src/lib.rs",
    "host/contract-check/src/policy.rs",
    "host/contract-check/open.rs",
]:
    x = metrics("" if p.endswith("open.rs") else before(p))
    y = metrics(P(p).read_text())
    delta[p] = {k: y[k] - x[k] for k in x}
    assert not any(delta[p][k] for k in ("unsafe", "asm", "traits", "macros"))
total = read(root / "n13/budget.json")["after"].copy()
total["lines"] += sum(d["lines"] for d in delta.values())
total["runtime"] += delta["components/protection/src/lib.rs"]["lines"]
total["scripts"] += 1
assert total["lines"] <= 10423
# Count generated items again as an upper bound, even though the template was counted.
generated = max(metrics(v["binding"])["lines"] for v in load("arm", "images").values())
assert total["lines"] + generated <= 10423
budget = read(root / "n14-full/budget.json")
assert total == budget["after"]
check(
    "budget.json",
    dict(
        totals=total,
        delta=delta,
        remaining=10423 - total["lines"],
        since_n9=total["lines"] - 9476,
        generated=generated,
        framework_edges=budget["framework_edges"],
        test=metrics(P("components/protection/tests/ready.rs").read_text())["lines"],
    ),
)
linked = {}
for d in ("n14-full", "n14-replay"):
    manifest = read(root / d / "manifest.json")
    for k, h in manifest.get("files", manifest).items():
        assert sha((root / d / k).read_bytes()) == h, k
    linked[d] = sha((root / d / "manifest.json").read_bytes())
assert read(root / "n14-full/manifest.json")["replay"] == linked["n14-replay"]
files = [
    P("tools/n6/observe.py"),
    P("host/contract-check/evidence.tsv"),
    P("host/contract-check/open.tsv"),
    *P("host/contract-check/review").glob("*.txt"),
    *P("tools/n14").glob("*.py"),
    *P("tools/n14").glob("*.ps1"),
]
check("sources.json", {str(p.as_posix()): sha(norm(p)) for p in files})
check(
    "manifest.json",
    dict(
        baseline=baseline,
        linked=linked,
        files={
            p.relative_to(out).as_posix(): sha(p.read_bytes())
            for p in out.rglob("*")
            if p.is_file() and p != out / "manifest.json"
        },
    ),
)
print("PASS hot-cache drift, rejections, source budgets and archived replay manifests")
