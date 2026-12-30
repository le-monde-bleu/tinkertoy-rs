"""Offline replay of four instrumented workloads, fingerprints and raw timings."""

from pathlib import Path as P
import sys, hashlib, json, gzip, statistics as st

sys.path.insert(0, "tools")
from active_report import replay

if not __debug__:
    raise SystemExit("assertions required")
d = P(sys.argv[1]) if len(sys.argv) > 1 else P(__file__).parent / "results"


def get(name):
    return json.loads((d / (name + ".json")).read_bytes())


def digest(p):
    return hashlib.sha256(P(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


for p, sha in get("sources").items():
    assert digest(p) == sha, p
for log, n in [("host", 53), ("miri", 8)]:
    assert (d / (log + ".txt")).read_text().count(" ... ok") == n
assert "E0382" in (d / "rejection.txt").read_text()
assert get("pool-images")["core"] == get("p16-images")["core"]
assert get("pool-images")["wiring"]["unsafe"] == 0
lcs = get("lcs-after")
ref = json.loads(P("experiments/p1016/results/recipe.json").read_bytes())["images"]
images = {}
for mode in ["p16", "p14", "pool", "linked"]:
    pin = get(mode + "-inputs")["pin"]
    assert pin == (
        "07be44d1c2fc652d03aea710e930a292bf2cc01d"
        if mode == "p14"
        else "d80a3031f2699240b89328933f01878217915f26"
    )
    rows = get(mode + "-images")["results"]
    assert len(rows) == (3 if mode == "p16" else 2)
    assert {x["target"] for x in rows} == {
        "thumbv7m-none-eabi",
        "i686-unknown-linux-gnu",
    }
    for x in rows:
        t = x["target"]
        label = mode if x["variant"] == "p9" else "cpp"
        (base,) = [a for a in ref if a["target"] == t and a["role"] == "gateway"]
        assert x["role"] == "gateway" and all(
            x[k] == base[k] for k in ["tx", "rx", "fragments"]
        )
        if label == "pool":
            assert lcs[t]["images"]["gateway"]["trusted"] == ["tt-startup"]
            assert {k for k, v in lcs[t]["expanded_hits"].items() if v} == {
                "tt-startup"
            }
        if t.startswith("thumb") and mode != "linked":
            images[label] = x["sha256"]
            if label == "p16":
                assert base["sha256"] == x["sha256"]
            sp = get(label + "-sp")
            trace = gzip.decompress((d / (label + "-sp.gz")).read_bytes())
            assert sp["meta"]["sha256"] == x["sha256"]
            assert (
                len(trace) == 32 * sp["meta"]["records"] + 8
                and int.from_bytes(trace[-8:], "little") == sp["meta"]["instructions"]
            )
            assert json.loads(json.dumps(replay(sp["meta"], trace))) == sp["active"]
            print(
                label,
                x["code"],
                x["ram"],
                sp["active"]["joint"],
                sp["active"]["exception_entries"]["11"],
            )
assert (
    images["cpp"]
    == hashlib.sha256(
        P("results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf").read_bytes()
    ).hexdigest()
)
assert len(set(images.values())) == 4


def check(x, a):
    assert len(x) == 1000 and a == dict(
        n=len(x),
        minimum=min(x),
        median=st.median(x),
        mean=st.mean(x),
        maximum=max(x),
        sd=st.stdev(x),
        p95=sorted(x)[949],
    )


for kind in ["guest", "rtt"]:
    g = get(kind)
    assert (
        g["elf"] == images
        and len(g["blocks"]) == 40
        and g["warm"] == 10
        and g["qemu"] == get("guest")["qemu"]
    )
    if kind == "guest":
        assert g["source"] == digest("experiments/phase1/uart.rs")
    for label in images:
        bs = [b for b in g["blocks"] if b["system"] == label]
        assert [b["index"] for b in bs] == list(range(10)) and all(
            len(b["raw"]) == 100 for b in bs
        )
        raw = [v for b in bs for v in b["raw"]]
        if kind == "rtt":
            check([v / 1e6 for v in raw], g[label])
        else:
            assert all(a < b < c < z for a, b, c, z in raw)
            for name, vals in zip(
                ("first_to_last", "last_to_last", "receive", "translate", "send"),
                zip(
                    *[
                        (z - a + 1, z - b + 1, b - a + 1, c - b, z - c)
                        for a, b, c, z in raw
                    ]
                ),
            ):
                check(list(vals), g[label][name])
print("PASS: 4 SP traces, 9 UART cases, 8000 samples")
