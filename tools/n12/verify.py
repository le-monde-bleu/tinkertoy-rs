"""Audit open composition and rerun stack analysis without booting an ELF."""

from pathlib import Path as P
import sys, hashlib, csv, gzip, json, re, tomllib
import subprocess as sp
from observe import history, levels, sequence

sys.path.insert(0, "tools/n11")
from compat import verify

sys.path.insert(0, "tools/n10")
from boot import sha
import active_report

assert __debug__
assert sys.argv[1:] in ([], ["--record"])
record = bool(sys.argv[1:])
out = P("results/open-assembly/n12")
prior = out.parent / "n10"


def read(p):
    return json.loads(p.read_bytes())


def load(name):
    return read(out / name)


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(name, obj):
    if record:
        (out / name).write_text(
            json.dumps(obj, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    assert load(name) == obj, name


def live(p):
    return [
        l.strip()
        for l in p.read_text().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


prev = out.parent / "n11"
facade = P("components/dispatch")
app = P("examples/n12/level/application/src")
files = {
    p.as_posix(): digest(p)
    for d in (facade, P("examples/n12"), P("assembly"), P("tools/n12"), P("tools/n11"))
    for p in d.rglob("*")
    if p.is_file() and not set(p.parts) & {"target", "__pycache__", "cargo-home"}
}
files["tools/active_trace.py"] = digest(P("tools/active_trace.py"))
check("sources.json", files)
for f, h in read(prev / "sources.json").items():
    if not f.startswith("tools/"):
        assert digest(P(f)) == h


def old(f):
    return [
        l.strip()
        for l in sp.check_output(
            ["git", "show", "ff44026:" + f], text=True
        ).splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


delta = {}
before = []
after = []
for f in files:
    if f.startswith(("assembly/", "components/dispatch/")) and f.endswith(".rs"):
        b = old(f) if f.startswith("assembly/") else []
        v = live(P(f))
        delta[f] = len(v) - len(b)
        before += b
        after += v
budget = read(prev / "budget.json")["totals"]
added = sum(delta.values())
for k in ["runtime", "lines"]:
    budget[k] += added
for key, pat in [
    ("traits", r"\bpub\s+trait\s"),
    ("macros", "macro_rules!"),
    ("unsafe", r"\bunsafe\b"),
    ("asm", r"\b(?:global_)?asm!"),
]:
    budget[key] += sum(bool(re.search(pat, l)) for l in after) - sum(
        bool(re.search(pat, l)) for l in before
    )
assert budget["lines"] <= 10423 and budget["unsafe"] == 50 and budget["asm"] == 16
assert list(tomllib.loads((facade / "Cargo.toml").read_text())["dependencies"]) == [
    "tinkertoy-rs",
    "tt-startup",
]
check(
    "budget.json",
    dict(
        totals=budget,
        delta=delta,
        added=added,
        since_n9=budget["lines"] - 9476,
        remaining=10423 - budget["lines"],
        framework_edges=16,
        example=sum(len(live(p)) for p in app.glob("*.rs") if p.name != "tests.rs"),
        tests=len(live(app / "tests.rs")),
    ),
)
print(budget, flush=True)


def vals(v):
    return v["sizes"] + [v.get("active", {}).get("joint", "")]


def diff(v, b):
    return [x - y if x != "" else "" for x, y in zip(vals(v), vals(b))]


compat = {}
for name in ["arm-open", "ia32-open", "n10/external", "n10/matched"]:
    new = load(name + ".json")
    base = read(prev / (name + ".json"))
    assert new.keys() == base.keys()
    for k, v in new.items():
        field = "history" if "external" in name else "trace"
        assert v[field] == base[k][field]
        compat[name + "/" + k] = diff(v, base[k])
        if name == "arm-open":
            raw = gzip.decompress(
                (out / ("n11-arm-open-" + k.replace(",", "-") + ".gz")).read_bytes()
            )
            assert active_report.replay(v["meta"], raw) == v["active"]
for f in ["tests", "n10/boundary", "n10/rejects", "arm-rejects", "ia32-rejects"]:
    new, base = load(f + ".json"), read(prev / (f + ".json"))
    if f == "tests":
        for row in new + base:
            row["passed"].sort()
    assert new == base, f
check("compatibility-deltas.json", compat)


def frames(v, thread, open_mode):
    samples = v["ia32_frames"]
    assert bytes(x["byte"] for x in samples) == bytes.fromhex(
        "".join(rx for _, rx in v["history"])
    )
    i = 0
    for _, rx in v["history"]:
        data = bytes.fromhex(rx)
        for _ in data:
            fs = samples[i]["frames"]
            assert any(f["slot"] == 0 and f["eax"] == 4 for f in fs), (i, fs)
            workers = [f["eax"] for f in fs if f["slot"] == 1]
            if thread and i:
                word = 0x1000000 | (data[1] << 8) | data[0]
                assert (word if open_mode else 0) in workers, (i, workers)
            else:
                assert not workers
            i += 1


cases = {"event", "threads", "stats", "threads,stats"}
allcases = cases | {"coop", "coop,stats", "clock", "clock,stats", "extra"}
summary = []
for a in ["arm", "ia32"]:
    denied = load(a + "-denied.json")
    assert len(denied) == 11 and "E0599" in denied["worker"]
    for k, v in denied.items():
        assert k == "worker" or k in v
    for p, h in load(a + "-open-kit.json").items():
        assert h in {
            sha(P(p)),
            digest(P(p)),
            hashlib.sha256(P(p).read_text().replace("\n", "\r\n").encode()).hexdigest(),
        }, p
    for impl, expected in [
        ("base", cases),
        ("hand", {"threads", "threads,stats"}),
        ("open", allcases),
    ]:
        images = load(f"{a}-{impl}-images.json")
        assert images.keys() == expected
        for mode, v in images.items():
            threaded = mode not in ["event", "stats", "extra"]
            assert v["history"] == history(levels, "stats" in mode)
            assert len(v["sha"]) == 64 and not any(
                "rust_alloc" in s for s in v["symbols"]
            )
            if impl == "open":
                assert any("tasks6worker" in s for s in v["symbols"]) == threaded
            causes = []
            if a == "arm":
                raw = gzip.decompress(
                    (
                        out / ("n12-arm-" + impl + "-" + mode.replace(",", "-") + ".gz")
                    ).read_bytes()
                )
                assert (
                    v["meta"]["sha256"] == v["sha"]
                    and active_report.replay(v["meta"], raw) == v["active"]
                )
                assert v["sections"][".stacks"] == 1040 * (1 + threaded)
                assert (
                    sequence(v["meta"], raw, causes)
                    == v["switches"]
                    == [0] + ([1, 0] * 6 if threaded else [])
                )
                assert causes == (
                    [15 if "clock" in mode else 11, 11] * 6 if threaded else []
                )
                assert v["active"]["exception_entries"]["22"] >= 6
            else:
                frames(v, threaded, impl == "open")
            summary.append([a, impl, mode, *vals(v), " ".join(map(str, causes))])
    wrap = load(a + "-wrap.json")
    assert wrap["sha"] == images["threads,stats"]["sha"] and wrap["history"] == history(
        levels * 43, True
    )
    if a == "ia32":
        frames(wrap, True, True)
if record:
    with (out / "sizes.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "arch impl mode file static_or_load msp task joint switch_exceptions".split()
        )
        w.writerows(summary)
assert [list(x.values()) for x in rows(out / "sizes.csv")] == [
    [str(c) for c in r] for r in summary
]
tests = load("level-tests.json")
assert len(tests) == 16
for runner in ["host", "miri"]:
    assert {x["features"] for x in tests if x["runner"] == runner} == (
        allcases - {"event", "extra"}
    ) | {"default"}
for x in tests:
    assert x["exit"] == 0 and set(x["passed"]) == {
        "roundtrip",
        "permissions",
        "post_hook_gate",
    }
verify(out, prior, read, rows, load, digest)
check(
    "manifest.json",
    {
        p.relative_to(out).as_posix(): sha(p)
        for p in out.rglob("*")
        if p.is_file() and p != out / "manifest.json"
    },
)
print(
    "PASS 30 images, 2 wrap runs, 22 compile rejections, 24 host + 24 Miri, historical regression"
)
