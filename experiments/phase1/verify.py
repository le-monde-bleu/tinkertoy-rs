"""Offline replay. Run from the repository root, without -O."""

import statistics as st
from run import P, read, sha, sys, gzip, json, here, pin

sys.path.insert(0, "experiments/tools")
import active_report as ar

if not __debug__:
    raise RuntimeError("assertions required")
o = P(sys.argv[1]) if len(sys.argv) > 1 else here / "results"


def get(k):
    return read(o / (k + ".json"))


assert get("inputs")["pin"] == pin
report = get("report")
images = report["images"]
assert len(images) == 9
for k, v in images.items():
    s = v["sections"]
    assert v["flash"] == sum(n for a, n, t in s.values() if t != "SHT_NOBITS")
    assert v["static"] == sum(
        n
        for name, (a, n, t) in s.items()
        if name != ".stacks" and 0x20000000 <= a < 0x20002000
    )
rows = get("p9")["results"]
previous = read(P("experiments/p1011/uart.json"))["results"]
assert len(rows) == 9
for role, size in dict(monitor=40, actuator=88, gateway=486).items():
    group = [v for v in rows if v["role"] == role]
    assert len(group) == 3 and len({(v["target"], v["variant"]) for v in group}) == 3
    for v in group:
        assert all(v[k] == group[0][k] for k in ("tx", "fragments", "normalized"))
        raw = bytearray.fromhex(v["rx"])
        if role != "gateway":
            raw[4:8] = bytes(4)
        assert len(raw) == size and raw.hex() == v["normalized"]
        if v["variant"] == "p9":
            fields = ("role", "variant", "target", "normalized")
            if v["target"].startswith("thumb"):
                fields += ("sha256",)
            else:
                a, b = get("ia32")[role]
                assert a["sha256"] == v["sha256"] and a["bss"] == b["bss"]
                assert (
                    b["path_bytes"] - a["path_bytes"] == 8
                    and b["load"] - a["load"] == 8 * a["occurrences"]
                )
            assert any(all(x[k] == v[k] for k in fields) for x in previous)
        else:
            for name, tag in [(v["variant"], "cpp-"), (f"cpp-{role}.elf", "original-")]:
                x = get("cpp-build")[name]
                assert x["original"] == x["rebuilt"] == images[tag + role]["sha256"]
        if v["target"].startswith("thumb"):
            key = ("p9-" if v["variant"] == "p9" else "cpp-") + role
            r = get(key)
            assert r["meta"]["sha256"] == v["sha256"] == images[key]["sha256"]
            trace = gzip.decompress((o / (key + ".gz")).read_bytes())
            assert (
                len(trace) == 32 * r["meta"]["records"] + 8
                and int.from_bytes(trace[-8:], "little") == r["meta"]["instructions"]
            )
            assert json.loads(json.dumps(ar.replay(r["meta"], trace))) == r["active"]
s = get("swap")
assert "Ready" in s["rust"] and "next" in s["cpp"] and len(s["images"]) == 2
for v in s["images"]:
    assert any(
        all(
            v[k] == x[k] for k in ("target", "variant", "role", "tx", "fragments", "rx")
        )
        and v["sha256"] != x["sha256"]
        for x in rows
    )
for name, n in (("field", 12), ("routes", 8)):
    x = get(name)
    assert n == len(x) == len({(v["variant"], v["target"]) for v in x})
    assert all(v["output"] == "AIR OK\n" for v in x)


def check(x, v):
    assert v == dict(
        n=1000,
        minimum=min(x),
        maximum=max(x),
        median=st.median(x),
        mean=st.mean(x),
        p95=sorted(x)[949],
        sd=st.stdev(x),
    )


for kind in ("rtt", "guest"):
    r = get(kind)
    assert (
        r["warm"] == 10 and len(r["blocks"]) == 20 and r["qemu"] == get("guest")["qemu"]
    )
    for i, b in enumerate(r["blocks"]):
        assert (
            b["index"] == i // 2
            and b["system"] == ("cpp", "rust", "rust", "cpp")[i % 4]
            and len(b["raw"]) == 100
        )
    for label, key in (("cpp", "cpp-gateway"), ("rust", "p9-gateway")):
        assert r["elf"][label] == images[key]["sha256"]
        x = [n for b in r["blocks"] if b["system"] == label for n in b["raw"]]
        if kind == "rtt":
            check([n / 1e6 for n in x], r[label])
        else:
            assert r["source"] == sha(here / "uart.rs")
            assert all(a < b < c < d for a, b, c, d in x)
            for col, values in zip(
                ("receive", "translate", "send", "first_to_last", "last_to_last"),
                zip(
                    *[
                        (b - a + 1, c - b, d - c, d - a + 1, d - b + 1)
                        for a, b, c, d in x
                    ]
                ),
            ):
                check(values, r[label][col])
print(
    "PASS: 9 images, 9 UART streams, 6 SP traces, 20 downstream runs, 2 swaps + 2 rejections, 4000 samples"
)
