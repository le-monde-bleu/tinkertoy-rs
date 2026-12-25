"""Audit open composition and rerun stack analysis without booting an ELF."""

from pathlib import Path as P
import os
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
out = P(os.getenv("TT_REPLAY_OUT", "results/open-assembly/n12-opt"))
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


prev = out.parent / "n12"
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
    if not f.startswith(("tools/", "examples/n12/")) and f not in (
        "assembly/port.rs",
        "components/dispatch/src/lib.rs",
    ):
        assert digest(P(f)) == h


def old(f):
    return [
        l.strip()
        for l in sp.check_output(
            ["git", "show", "f809a80:" + f], text=True
        ).splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


delta = {}
before = []
after = []
for f in files:
    if (
        f.startswith(("assembly/", "components/dispatch/"))
        and f.endswith(".rs")
        and "/tests/" not in f
    ):
        b = old(f)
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
        port_tests=len(live(facade / "tests/permanent.rs")),
    ),
)


def complexity(lines):
    return dict(
        lines=len(lines),
        cfg=sum(l.startswith("#[cfg(") for l in lines),
        public_methods=sum(l.startswith("pub fn ") for l in lines),
    )


previous_app = [
    l for f in ["lib.rs", "level.rs", "tasks.rs"] for l in old((app / f).as_posix())
]
current_app = [l for f in app.glob("*.rs") if f.name != "tests.rs" for l in live(f)]
check(
    "complexity.json",
    dict(
        framework_files_before=complexity(before),
        framework_files_after=complexity(after),
        application_before=complexity(previous_app),
        application_after=complexity(current_app),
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
dynamic = {
    "lifecycle",
    "lifecycle,stats",
    "lifecycle,coop",
    "lifecycle,clock",
    "lifecycle,coop,stats",
    "lifecycle,clock,stats",
}


def dependency_graph():
    graph = {}
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        for mode in sorted((allcases - {"extra"}) | dynamic):
            args = [] if mode == "event" else ["--features", mode]
            command = [
                "cargo",
                "tree",
                "--frozen",
                "--target",
                target,
                "--prefix",
                "depth",
                "--format",
                "{p}",
                *args,
            ]
            tree = sp.check_output(
                command,
                cwd=app.parents[1],
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            graph[target + "/" + mode] = [l.split()[0] for l in tree.splitlines()]
    return graph


if record:
    check("dependencies.json", dependency_graph())
graph = load("dependencies.json")
assert len(graph) == 28
for config, nodes in graph.items():
    mode = config.split("/")[1]
    expected = {
        "level-node",
        "level-logic",
        "tt-dispatch",
        "tt-startup",
        "tt-interfaces",
        "tinkertoy-rs",
    }
    if mode in dynamic:
        expected.add("tt-compose")
    assert {n.lstrip("0123456789") for n in nodes} == expected, config

changes = {}
summary = []
attribution = {}
for runner in ["host", "miri"]:
    log = load("geometry-" + runner + ".json")
    assert log == {
        "exit": 0,
        "passed": [
            "permanent_stack_windows",
            "projected_ready_matrix",
            "sparse_namespace",
        ],
    }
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
        ("old", allcases - {"extra"}),
        ("pool", {"threads", "threads,stats"}),
        ("index", allcases - {"extra"}),
        ("borrow", allcases - {"extra"}),
        ("open", allcases | dynamic),
        ("fixed", allcases | dynamic),
    ]:
        inputs = load(f"{a}-{impl}-inputs.json")
        baseline = load(f"{a}-open-inputs.json")
        if impl in ("index", "borrow", "fixed"):
            assert {k for k in baseline if baseline[k] != inputs[k]} == (
                {"assembly/port.rs"}
                if impl == "fixed"
                else {"components/dispatch/src/lib.rs"}
            )
        if impl == "pool":
            origin = load(f"{a}-old-inputs.json")
            assert {k for k in origin if origin[k] != inputs[k]} == {
                "components/composition/src/lib.rs",
                "examples/n12/level/application/src/tasks.rs",
            }
        if impl == "fixed":
            for f, h in inputs.items():
                assert h in {
                    sha(P(f)),
                    digest(P(f)),
                    hashlib.sha256(
                        P(f).read_text().replace("\n", "\r\n").encode()
                    ).hexdigest(),
                }, f
        images = load(f"{a}-{impl}-images.json")
        assert images.keys() == expected
        for mode, v in images.items():
            threaded = mode not in ["event", "stats", "extra"]
            assert v["history"] == history(levels, "stats" in mode)
            assert len(v["sha"]) == 64 and not any(
                "rust_alloc" in s for s in v["symbols"]
            )
            if impl == "old":
                frozen = read(prev / (a + "-open-images.json"))[mode]
                assert (
                    v["history"] == frozen["history"] and v["sizes"] == frozen["sizes"]
                )
            if impl == "fixed":
                origin = load(a + "-old-images.json")
                if mode in origin:
                    changes[a + "/" + mode] = diff(v, origin[mode])
                    assert v["history"] == origin[mode]["history"]
                    assert v["sizes"][0] <= origin[mode]["sizes"][0]
                assert not any(
                    "4heap" in sym or "Heap$LT" in sym for sym in v["symbols"]
                )
                if mode != "extra":
                    has_book = mode in dynamic
                    assert v["compiled_compose"] == has_book
                    assert any("FreeList" in sym for sym in v["symbols"]) == has_book
                    if not has_book:
                        assert not any(
                            "tt_compose" in sym or "9scheduler" in sym
                            for sym in v["symbols"]
                        )
            if impl in ("fixed", "open", "old", "pool", "index", "borrow"):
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
                if impl == "fixed":
                    start = 0x20000000 + v["sizes"][1]
                    windows = [
                        region
                        for name, region in v["meta"]["stacks"].items()
                        if name != "irq"
                    ]
                    assert windows == [
                        [start + 16 + 1040 * i, 1024] for i in range(1 + threaded)
                    ]
                    assert start + 1040 * len(windows) <= v["meta"]["stacks"]["irq"][0]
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
                frames(v, threaded, impl not in ("base", "hand"))
            summary.append([a, impl, mode, *vals(v), " ".join(map(str, causes))])
    wrap = load(a + "-wrap.json")
    assert wrap["sha"] == images["threads,stats"]["sha"] and wrap["history"] == history(
        levels * 43, True
    )
    if a == "ia32":
        frames(wrap, True, True)
    for mode in sorted(allcases - {"extra"}):
        group = {}
        for impl in ["old", "index", "borrow", "open", "fixed"] + (
            ["pool"] if mode in ("threads", "threads,stats") else []
        ):
            group[impl] = load(f"{a}-{impl}-images.json")[mode]
        pairs = [
            ("old", "open"),
            ("open", "fixed"),
            ("open", "index"),
            ("open", "borrow"),
        ]
        if "pool" in group:
            pairs.append(("old", "pool"))
        if "threads" in mode or "coop" in mode or "clock" in mode:
            alt = "lifecycle" + (
                "," + mode if "threads" not in mode else mode[len("threads") :]
            )
            group["dynamic"] = images[alt]
            assert group["dynamic"]["history"] == group["fixed"]["history"]
            pairs += [("old", "dynamic"), ("dynamic", "fixed")]
        attribution[a + "/" + mode] = {
            x + "-to-" + y: diff(group[y], group[x]) for x, y in pairs
        }
check("attribution.json", attribution)
check("deltas.json", changes)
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
assert len(tests) == 28
for runner in ["host", "miri"]:
    assert {x["features"] for x in tests if x["runner"] == runner} == (
        allcases - {"event", "extra"}
    ) | {"default"} | dynamic
for x in tests:
    assert x["exit"] == 0 and set(x["passed"]) == {
        "roundtrip",
        "permissions",
        "post_hook_gate",
        "interrupt_order",
        "projected_peer",
    }
assert len(summary) == 124
assert len(changes) == 16
print("PASS 124 images, 70+70 level tests and 3+3 port tests", flush=True)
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
    "PASS 2 wrap runs, 22 compile rejections, compatibility and historical regression"
)
