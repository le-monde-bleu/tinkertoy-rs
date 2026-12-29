"""Offline replay, from repository root with assertions enabled."""

import json, sys, statistics as st, gzip, hashlib
from pathlib import Path as P

sys.path.insert(0, "tools")
import active_report as ar

if not __debug__:
    raise RuntimeError("assertions required")
dest = P(sys.argv[1]) if len(sys.argv) > 1 else P("experiments/p1014/results")


def get(name):
    return json.loads((dest / (name + ".json")).read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


old = json.loads(P("experiments/p1013/results/unified.json").read_bytes())
assert get("inputs")["pin"] == "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
assert len(old["images"]) == 6
for a, b in zip(old["images"], get("after")["images"], strict=True):
    assert all(
        a[k] == b[k]
        for k in ("target", "role", "tx", "fragments", "normalized", "bss", "stack")
    )
    for v in (a, b):
        raw = bytearray.fromhex(v["rx"])
        if v["role"] != "gateway":
            raw[4:8] = bytes(4)
        assert raw.hex() == v["normalized"]
    if "active" in b:
        key = "p9-" + b["role"]
        r = get(key)
        assert r["meta"]["sha256"] == b["sha256"]
        trace = gzip.decompress((dest / (key + ".gz")).read_bytes())
        assert (
            json.loads(json.dumps(ar.replay(r["meta"], trace)))
            == r["active"]
            == b["active"]
        )
        if b["role"] == "gateway":
            images = dict(before=a["sha256"], after=b["sha256"])
            assert a["active"]["exception_entries"]["11"] - b["active"][
                "exception_entries"
            ]["11"] == 7 * len(b["tx"])
assert images["before"] != images["after"]
for kind in ("rtt", "guest"):
    data = get(kind)
    assert data["elf"] == images and data["warm"] == 10 and len(data["blocks"]) == 20
    assert data["qemu"] == get("guest")["qemu"]
    assert get("guest")["source"] == sha(P("experiments/phase1/uart.rs"))
    for i, b in enumerate(data["blocks"]):
        assert (
            b["system"] == ("before", "after", "after", "before")[i % 4]
            and b["index"] == i // 2
            and len(b["raw"]) == 100
        )
    for label in images:
        samples = [v for b in data["blocks"] if b["system"] == label for v in b["raw"]]
        if kind == "guest":
            assert all(a < b < c < d for a, b, c, d in samples)
            series = zip(
                zip(
                    *[
                        (b - a + 1, c - b, d - c, d - a + 1, d - b + 1)
                        for a, b, c, d in samples
                    ]
                ),
                [
                    data[label][k]
                    for k in (
                        "receive",
                        "translate",
                        "send",
                        "first_to_last",
                        "last_to_last",
                    )
                ],
            )
        else:
            series = [([x / 1e6 for x in samples], data[label])]
        for xs, r in series:
            assert r == dict(
                n=1000,
                mean=st.mean(xs),
                median=st.median(xs),
                sd=st.stdev(xs),
                minimum=min(xs),
                maximum=max(xs),
                p95=sorted(xs)[949],
            )
for t in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
    assert get("probe")[t] == dict(
        gateway=True, monitor=False, actuator=False, **{"0": "E0080", "33": "E0080"}
    )
for k in ("custom", "absent"):
    assert len(get("probe")[k]) == 4
assert "6 passed; 0 failed" in (dest / "miri.txt").read_text()
print(
    "PASS: six UART streams, three SP traces, 63 fewer SVCs, 4000 samples, Miri and provider probes"
)
