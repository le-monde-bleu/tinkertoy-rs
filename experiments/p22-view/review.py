"""Check hashes, replay traces and rederive timing summaries. No simulator required."""

import csv, gzip, json, statistics as st, hashlib, sys, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/tools")
from active_report import replay

if not __debug__:
    raise RuntimeError("enable assertions")
root = P(sys.argv[1]) if len(sys.argv) > 1 else P(__file__).parent / "results"


def read(file):
    return json.loads((root / file).read_bytes())


src = read("inputs.json")
for f, h in src["changed"].items():
    assert hashlib.sha256(P(f).read_text(encoding="utf8").encode()).hexdigest() == h
sp.run(["git", "diff", "--quiet", src["branch_base"], "--", "foundation"], check=True)
guest = read("guest.json")
rtt = read("rtt.json")
layout = read("layout.json")
assert guest["elf"] == rtt["elf"] and guest["qemu"] == rtt["qemu"]
assert guest["warm"] == rtt["warm"] == 10
old = json.loads(P("experiments/p22-eval/results/guest.json").read_bytes())
assert old["qemu"] == guest["qemu"] and old["source"] == guest["source"]
for name, prior in [("batch", "rust"), ("word", "word"), ("cpp", "cpp")]:
    assert old["elf"][prior] == guest["elf"][name]
samples = read("p9.json")["results"]
assert len(samples) == 6
for item in samples:
    assert all(item[k] == samples[0][k] for k in ("tx", "rx", "fragments"))
    if item["target"].startswith("thumb"):
        assert guest["elf"][item["variant"]] == item["sha256"]


def groups(r, label):
    rows = [x for x in r["blocks"] if x["system"] == label]
    assert [x["index"] for x in rows] == list(range(10))
    assert all(len(x["raw"]) == 100 for x in rows)
    return [x["raw"] for x in rows]


def window(row):
    a, b, c, d = row
    assert a <= b < c <= d
    return d - a + 1


rows = []
for name, h in guest["elf"].items():
    image = layout[name]
    assert image["sha256"] == h
    stats = []
    for folder in ("", "trial2", "trial3"):
        path = P(folder) / (name + "-gateway.json")
        record = read(path)
        meta = record["meta"]
        assert meta["sha256"] == h and len(meta["stacks"]) == 5
        raw = gzip.decompress((root / path.with_suffix(".gz")).read_bytes())
        assert int.from_bytes(raw[-8:], "little") == meta["instructions"]
        a = replay(meta, raw)
        assert json.loads(json.dumps(a)) == record["active"]
        stats.append(a)
    ram = flash = 0
    for label, addr, length, kind in image["sections"]:
        if kind != "SHT_NOBITS":
            flash += length
        if 0x20000000 <= addr < 0x20010000 and label != ".stacks":
            ram += length - sum(
                max(0, min(addr + length, b + n) - max(addr, b))
                for b, n in meta["stacks"].values()
            )
    assert (flash, ram, ram + sum(x[1] for x in meta["stacks"].values()) + 64) == (
        image["flash"],
        image["static"],
        image["budget"],
    )
    times = sorted(ns / 1e6 for group in groups(rtt, name) for ns in group)
    counts = sorted(window(x) for group in groups(guest, name) for x in group)
    assert (
        st.median(counts) == guest[name]["first_to_last"]["median"]
        and times[949] == rtt[name]["p95"]
    )
    assert (
        st.median(times) == rtt[name]["median"]
        and counts[949] == guest[name]["first_to_last"]["p95"]
    )
    row = dict(version=name, flash=flash, ram=ram, budget=image["budget"])
    for key in ("kernel", "user", "total", "joint"):
        row[key] = st.median(x[key] for x in stats)
    for part, fn in [
        ("receive", lambda a, b, c, d: b - a + 1),
        ("translate", lambda a, b, c, d: c - b),
        ("send", lambda a, b, c, d: d - c),
    ]:
        row[part] = st.median(fn(*x) for group in groups(guest, name) for x in group)
        assert row[part] == guest[name][part]["median"]
    row.update(
        instructions=st.median(counts),
        instr_p95=counts[949],
        rtt_ms=round(st.median(times), 4),
        rtt_p95_ms=round(times[949], 4),
    )
    for title, data, fn in [("instr", guest, window), ("rtt", rtt, lambda x: x)]:

        def medians(k):
            return [st.median(map(fn, b)) for b in groups(data, k)]

        row["view_lower_" + title] = sum(
            a < b for a, b in zip(medians("view"), medians(name))
        )
    rows.append(row)
with (root / "summary.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print((root / "summary.csv").read_text())
