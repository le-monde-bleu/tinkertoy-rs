"""Recompute N13 evidence from two board archives, contract sources and test logs."""

import csv, gzip, hashlib, io, json, sys, tomllib
from pathlib import Path as P

sys.path.insert(0, "tools/n12")
import observe as obs

assert __debug__ and sys.argv[1:] in ([], ["--record"])
import os

out = P(os.getenv("TT_PROTECTION_OUT", "results/open-assembly/n13"))
replay14 = out.name == "n14-full"
prior = out.parent / "n12-opt"
relay = out.parent / ("n14-replay" if replay14 else "n13-replay")


def read(p):
    return json.loads(p.read_bytes())


def load(k):
    return read(out / (k + ".json"))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def norm(p):
    return p.read_bytes().replace(b"\r\n", b"\n")


def matches(p, h):
    b = norm(p)
    return h in (sha(b), sha(b.replace(b"\n", b"\r\n")))


def check(name, x):
    if isinstance(x, list):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(x)
        s = buf.getvalue()
    else:
        s = json.dumps(x, sort_keys=True, indent=2) + "\n"
    if sys.argv[1:]:
        (out / name).write_text(s, newline="\n")
    assert (out / name).read_bytes() == s.encode(), name


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


index = P("results/native/n8/contract-map.csv")
links = {
    "issue": "Delivery.issue constructor+runtime issue_owner",
    "write": "Delivery.write runtime producer_order",
    "cancel": "Delivery.cancel runtime timeout_late",
    "stop": "Delivery.stop runtime producer_order",
    "give": "Delivery.give runtime timeout_late",
    "fifo": "WithQueue.command sealed+runtime fifo_loan",
    "notice": "Delivery.notice runtime producer_order",
    "ready": "Delivery.commit runtime producer_order",
    "pool": "Delivery.new borrow+runtime fifo_loan",
    "commit": "Delivery.commit runtime ack_backpressure",
    "ack": "Delivery.ack type+runtime ack_backpressure",
    "admit": "Domain.register constructor+runtime registration_rollback",
    "choose": "Domain.current runtime ready_isolation",
    "withdraw": "Domain.park runtime frame_last_use",
    "rotate": "Domain.rotate runtime ready_isolation",
    "reserve": "CheckedBook.take runtime book_quarantine",
    "publish": "Domain.register runtime registration_rollback",
    "save": "Domain.park port+runtime frame_last_use",
    "retire": "Domain.retire borrow+runtime frame_last_use",
    "reclaim": "CheckedBook.put runtime failed_reclaim_closes_admission",
}
tests = load("tests")
for runner in ("host", "miri"):
    runs = {
        r["features"]: r["passed"]
        for r in tests
        if r["runner"] == runner and r["exit"] == 0
    }
    assert set(runs) == set(
        "contracts direct held managed held,managed probe probe,shift held,stats".split()
    )
    assert set(runs.pop("contracts")) == {v.split()[2] for v in links.values()}
    assert all(x == ["tests::retry_after_bad_reply"] for x in runs.values())
assert len(tests) == 16
base = rows(index)
assert len(base) == 20 and {r["operation"] for r in base} == links.keys()
mapping = [
    [
        *base[0],
        "resource",
        "pre",
        "post",
        "refusal",
        "assumes",
        "connection",
        "entry",
        "enforcement",
        "test",
    ]
]
for r in base:
    p = P(r["source"])
    assert matches(p, r["digest"]), p
    op = r["operation"]
    (c,) = [x for x in rows(p) if x["id"] == op]
    edge = {
        "async": "producer->Delivery->consumer",
        "ready": "controller->Multi->CheckedReady",
        "stack": "controller->CheckedBook->allocator",
    }[r["scope"]]
    mapping.append(
        [
            *r.values(),
            *(c[k] for k in ("resource", "pre", "post", "refusal", "assumes")),
            edge,
            *links[op].split(),
        ]
    )
check("contract-map.csv", mapping)


def frames(v, mode):
    it = iter(v["ia32_frames"])
    for i, (tx, rx) in enumerate(v["history"]):
        data = bytes.fromhex(rx)
        for byte in data:
            item = next(it)
            assert item["byte"] == byte
            fs = item["frames"]
            assert any(f["slot"] == 0 and f["eax"] == 4 for f in fs)
            workers = [f["eax"] for f in fs if f["slot"] == 1]
            if not i:
                assert not workers
            else:
                serial = 1 + (i - 1) * (3 if "probe" in mode else 1)
                goal = data[0]
                word = (
                    ((goal & 1) << 31)
                    | ((int(tx, 16) + 1) << 24)
                    | (serial << 8)
                    | goal
                )
                assert workers == [word], (mode, i, workers, word)
    assert next(it, None) is None


def vals(v):
    return v["sizes"] + [v.get("active", {}).get("joint", "")]


def delta(v, b):
    return [x - y if x != "" else "" for x, y in zip(vals(v), vals(b))]


table = [
    (
        "arch mode file static_or_load msp task joint reference delta_file delta_static_or_load delta_msp delta_task delta_joint"
    ).split()
]
inputs = load("arm-inputs")
assert inputs == load("ia32-inputs")
for name, h in inputs.items():
    assert matches(P(name), h), name
for a in ["arm", "ia32"]:
    images = load(a + "-images")
    assert set(images) == set(
        "direct held managed held,managed shift held,shift held,managed,shift probe probe,shift held,stats".split()
    )
    rejects = load(a + "-rejects")
    assert len(rejects) == 6
    for key, err in zip(
        "opaque issuer no_ack foreign_fifo last_access aliased".split(),
        "0616 0603 0599 0277 0502 0499".split(),
    ):
        assert "E" + err in rejects[key]
    old = read(prior / f"{a}-fixed-images.json")
    fresh = read(relay / f"{a}-fixed-images.json")
    assert old.keys() == fresh.keys()
    for m, x in old.items():
        assert (
            x["sizes"] == fresh[m]["sizes"] and x["history"] == fresh[m]["history"]
        ), (a, m)
    for m, v in images.items():
        ref = (
            "lifecycle"
            if "managed" in m or "probe" in m
            else "threads,stats" if "stats" in m else "threads"
        )
        assert (
            v["history"] == obs.history(obs.levels, "stats" in m) == old[ref]["history"]
        )
        if a == "arm":
            raw = gzip.decompress(
                (out / ("n12-arm-n13-" + m.replace(",", "-") + ".gz")).read_bytes()
            )
            causes = []
            assert (
                v["meta"]["sha256"] == v["sha"]
                and obs.ar.replay(v["meta"], raw) == v["active"]
            )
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
            start = 0x20000000 + v["sizes"][1]
            stacks = v["meta"]["stacks"]
            assert [stacks[k] for k in ("owner", "worker")] == [
                [start + 16 + i * 1040, 1024] for i in range(2)
            ]
            assert start + 2080 <= stacks["irq"][0]
        else:
            frames(v, m)
        table.append([a, m, *vals(v), "N12-OPT " + ref, *delta(v, old[ref])])
    for m, b in [
        ("held", "direct"),
        ("held,managed", "managed"),
        ("held,shift", "shift"),
        ("held,managed", "held"),
    ]:
        table.append([a, m, *vals(images[m]), "N13 " + b, *delta(images[m], images[b])])
    for m in ("held", "probe"):
        wrap = load(a + "-" + m + "-wrap")
        assert wrap["sha"] == images[m]["sha"] and wrap["history"] == obs.history(
            obs.levels * 43, False
        )
        if a == "ia32":
            frames(wrap, m)
check("sizes.csv", table)
stack = [
    [
        "build",
        "mode",
        "watermark_msp",
        "boot_msp_depth",
        "active_msp_depth",
        "active_joint",
        "irq_capacity",
    ]
]
for root, label, modes in [
    (prior, "fixed", ["threads", "threads,stats", "lifecycle"]),
    (out, "n13", load("arm-images")),
]:
    records = read(
        root / ("arm-fixed-images.json" if root == prior else "arm-images.json")
    )
    for mode in modes:
        v = records[mode]
        raw = gzip.decompress(
            (root / f"n12-arm-{label}-{mode.replace(',', '-')}.gz").read_bytes()
        )
        lo, n = v["meta"]["stacks"]["irq"]
        active = obs.ar.replay(v["meta"], raw)
        assert active == v["active"]
        peak = max(
            lo + n - msp
            for seq, _, _, _, msp, _, _ in obs.ar.RECORD.iter_unpack(
                memoryview(raw)[:-8]
            )
            if seq < active["first"]
        )
        assert 0 <= peak <= n
        stack.append(
            [label, mode, v["sizes"][2], peak, active["kernel"], active["joint"], n]
        )
check("stack.csv", stack)

assert load("exhaustion") == dict(
    runner="host", passed="serial_never_wraps", requests=65535, exit=0
)


def live(s):
    return [
        l.strip()
        for l in s.splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


def metrics(lines):
    return dict(
        lines=len(lines),
        cfg=sum(l.startswith("#[cfg(") for l in lines),
        public_methods=sum(l.startswith("pub fn ") for l in lines),
    )


crate = P("components/protection")
lib = live((crate / "src/lib.rs").read_text())
source, unit = (
    P("examples/n13/level/application/src/lib.rs").read_text().split("#[cfg(test)]")
)
shared = live(P("examples/n12/level/application/src/level.rs").read_text())
import re

for line in lib + live(source):
    assert not re.search(
        r"\bunsafe\b|\b(?:global_)?asm!|macro_rules!|\bpub\s+trait\s", line
    )
budget = read(prior / "budget.json")
assert read(relay / "budget.json") == budget
deps = tomllib.loads((crate / "Cargo.toml").read_text())["dependencies"]
assert set(deps) == {"tt-control", "tt-resource-guards", "tinkertoy-rs"}
totals = budget["totals"].copy()
for k in ("lines", "runtime"):
    totals[k] += len(lib)
if replay14:
    import subprocess

    for f in ("host/contract-check/src/lib.rs", "host/contract-check/src/policy.rs"):
        old = subprocess.check_output(["git", "show", "76f1dc6:" + f], text=True)
        totals["lines"] += len(live(P(f).read_text())) - len(live(old))
    totals["lines"] += len(live(P("host/contract-check/open.rs").read_text()))
    totals["scripts"] += 1
assert totals["lines"] <= 10423
check(
    "budget.json",
    dict(
        before=budget["totals"],
        after=totals,
        framework_edges=budget["framework_edges"] + len(deps) + int(replay14),
        dependencies=list(deps),
        new_framework=metrics(lib),
        remaining=10423 - totals["lines"],
        since_n9=totals["lines"] - 9476,
        example_before=read(prior / "complexity.json")["application_after"],
        example_after=metrics(live(source) + shared),
        shared=len(shared),
        tests=sum(len(live(p.read_text())) for p in (crate / "tests").glob("*.rs"))
        + 1
        + len(live(unit)),
    ),
)
paths = [index, *(P(r["source"]) for r in base), P("tools/active_trace.py")]
for d in [
    crate,
    P("examples/n13"),
    P("tools/n13"),
    P("tools/n12"),
    P("tools/n11"),
    P("tools/n10"),
]:
    paths.extend(
        p
        for p in d.rglob("*")
        if p.is_file() and not set(p.parts) & {"target", "__pycache__", "cargo-home"}
    )
check("sources.json", {p.as_posix(): sha(norm(p)) for p in paths})
print(
    "PASS 20 contract operations, 18 host, 17 Miri, 20 images + 4 long runs, 12 compile rejects",
    flush=True,
)
exits = read(relay / "regression/exits.json")
assert len(exits) == 38 and not any(exits.values())
baseline = "1eb9e6b863b6d139cde55c0f150ab9bc7ebb254e"
if replay14:
    baseline = "76f1dc65214330b4c201b433892ad33cfeb75f7a"
assert read(relay / "regression/revisions.json")["baseline"] == baseline
for root in [relay, prior]:
    for name, h in read(root / "manifest.json").items():
        assert sha((root / name).read_bytes()) == h, (root, name)
check(
    "manifest.json",
    dict(
        baseline=baseline,
        replay=sha((relay / "manifest.json").read_bytes()),
        prior=sha((prior / "manifest.json").read_bytes()),
        files={
            p.name: sha(p.read_bytes())
            for p in out.iterdir()
            if p.is_file() and p.name != "manifest.json"
        },
    ),
)
print("PASS historical archive and N13 manifest")
