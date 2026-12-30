"""Recalculate the report from raw samples, release metadata and compressed SP records."""

from common import *
import gzip, statistics as st, struct


def load(name):
    return r.read(dest / (name + ".json"))


def stats(groups):
    assert len(groups) == 10 and all(len(b) == 100 for b in groups)
    flat = sum(groups, [])
    meds = list(map(st.median, groups))
    return dict(
        median=st.median(flat),
        p95=sorted(flat)[949],
        group_range=[min(meds), max(meds)],
    )


def code(p):
    src = p.read_text(encoding="utf8").split("#[cfg(test)]")[0]
    return sum(
        1 for l in src.splitlines() if l.strip() and not l.lstrip().startswith("//")
    )


src = (
    P("experiments/tools/active_report.py")
    .read_text()
    .replace('lifecycle = meta.get("role") == "lifecycle"', "lifecycle = False")
    .replace(
        '("pipeline", "jobs", "sampler")',
        '("pipeline", "jobs", "sampler","edge","thermal","lifecycle")',
    )
)
scope = {"__name__": "replay"}
exec(src, scope)


def check_trace(name, row):
    t = load(name + "-sp")
    raw = gzip.decompress((dest / (name + "-sp.gz")).read_bytes())
    assert row["sha256"] == t["meta"]["sha256"]
    active = scope["replay"](t["meta"], raw)
    assert json.loads(json.dumps(active)) == t["active"]
    if "svc" in t:
        prev = 0
        calls = []
        for seq, _, _, _, _, _, x in struct.iter_unpack("<Q6I", raw[:-8]):
            if seq >= active["first"] and x == 11 and prev != 11:
                calls.append(seq)
            prev = x
        assert calls == t["svc"] and len(calls) == 19
    return t


gateway = load("gateway")
raw = load("guest")
rtt = load("rtt")
assert raw["qemu"] == rtt["qemu"] and raw["warm"] == rtt["warm"] == 10
summary = {}
for label in ["word", "pool", "safe"]:
    row = next(x for x in gateway if x["target"] == arm and x["recipe"] == label)
    assert raw["elf"][label] == rtt["elf"][label] == row["sha256"]
    t = check_trace(label, row)

    def groups(data):
        b = [x for x in data["blocks"] if x["system"] == label]
        assert [x["index"] for x in b] == list(range(10))
        return [x["raw"] for x in b]

    sample = groups(raw)
    d = {
        name: stats([[fn(*x) for x in b] for b in sample])
        for name, fn in [
            ("first_to_last", lambda a, b, c, d: d - a + 1),
            ("last_to_last", lambda a, b, c, d: d - b + 1),
            ("receive", lambda a, b, c, d: b - a + 1),
            ("translate", lambda a, b, c, d: c - b),
            ("send", lambda a, b, c, d: d - c),
        ]
    }
    for k in d:
        assert all(d[k][v] == raw[label][k][v] for v in ["median", "p95"])
    d["rtt_ms"] = stats([[x / 1e6 for x in b] for b in groups(rtt)])
    d["svc"] = t["active"]["exception_entries"]["11"]
    summary[label] = d
rows = load("sampler")
controls = {}
for name in ("Full", "Auto", "Manual", "central", "local"):
    a, b = [x for x in rows if x["recipe"] == name]
    assert a["output"] == b["output"] == rows[0]["output"]
    if name == "Manual":
        assert [a["load"], b["load"]] == [
            x["load"] for x in rows if x["recipe"] == "Auto"
        ]
        continue
    s = check_trace(name, a)["svc"]
    m = b["marks"]
    funcs = load(name + "-map")
    controls[name] = dict(
        arm=s[-1] - s[0],
        ia32=m[-1] - m[0],
        main=max(v[0] for v in funcs.values()),
        service=sum(
            size
            for size, sym, _ in funcs.values()
            if "services" in sym or "compare" in sym
        ),
    )
all_rows = load("water") + load("work")
for row in all_rows:
    if row["target"] == arm:
        check_trace(row["role"], row)
all_rows.extend(x for x in gateway if x["recipe"] == "safe")
all_rows.extend(dict(x, role="sampler") for x in rows if x["recipe"] == "Auto")
assert len(all_rows) == 16
for target in {row["target"] for row in all_rows}:
    assert {row["role"] for row in all_rows if row["target"] == target} == set(
        "monitor actuator gateway pipeline lifecycle sampler thermal edge".split()
    )
for mode in ("central", "local"):
    assert (dest / (mode + ".txt")).read_text().count("mismatches=0") == 2
paths = [
    P("systems/workloads/src"),
    P("systems/sampler/src"),
    P("systems/irrigation/src"),
    P("systems/mixed/src"),
    P("modules/src/services/full.rs"),
    P("modules/src/services/pool.rs"),
    *P("experiments/p19").glob("*.rs"),
]
loc = {
    str(p.as_posix()): sum(map(code, p.rglob("*.rs"))) if p.is_dir() else code(p)
    for p in paths
}
r.write(
    dest / "summary.json",
    dict(
        gateway=summary,
        sampler=controls,
        nonblank=loc,
        toolchain=sp.check_output(["rustc", "-Vv"]).decode(),
    ),
)
print(controls, loc)
for k, v in summary.items():
    print(k, v["first_to_last"], v["last_to_last"], v["rtt_ms"])
