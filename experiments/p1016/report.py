"""Offline P10.16 source and trace audit, from the workspace root."""

import sys, json, gzip, hashlib
from pathlib import Path as P

sys.path[:0] = ["experiments/p1015", "experiments/tools", "experiments/tools/n21"]
from table_vi import audit, categories, rust
from active_report import replay
from scope import metrics

if not __debug__:
    raise SystemExit("assertions required")

out = P(__file__).parent / "results"
prev = out.parents[1] / "p1015/results"


def load(path):
    return json.loads(path.read_bytes())


before = load(prev / "table-vi.json")
roles = ["monitor", "actuator", "gateway"]
result = {"categories": categories}
for role, main in zip(
    roles,
    [
        "M12-14,76-93 B37-39,95-95 C40-40,45-45 S41-41 I42-44,58-75 A46-55 D56-57,94-94",
        "M12-14,75-95 B38-40,97-97 C41-41,46-47 S42-42 I43-45,49-60,72-74 A61-69 D70-71,96-96",
        "M11-38 C46-48 B49-60,64-67,69-69,99-99 A61-63,68-68 D81-91,93-94,96-98 I92-92,95-95",
    ],
):
    paths = {role + ".rs": main}
    if role == "gateway":
        paths["lib.rs"] = (
            "C20-24,31-31,37-38,40-40,46-52,91-91 S28-28,32-32,39-39,41-41 T33-36,42-45,69-77 A53-61 M62-68 I78-90"
        )
    else:
        paths.update({"lib.rs": "I11-18", "event_port.rs": "B16-35"})
        if role == "actuator":
            paths["../../../apps/actuator/src/lib.rs"] = "M12-18"
    row = result[role] = audit(rust, paths, False)
    print(
        role,
        [
            (k, sum(before[role]["rust"]["counts"][k]), sum(row["counts"][k]))
            for k in ("physical", "substantive")
        ],
        row["counts"]["substantive"],
    )
    print({p: len(v["substantive"]) for p, v in row["files"].items()})
record = out / "table-vi.json"
if "--record" in sys.argv:
    record.write_text(json.dumps(result, indent=2) + "\n", newline="\n")
assert load(record) == result
data = load(out / "recipe.json")
for key, dirs in [
    ("core", ["foundation", "modules/src", "composition/src"]),
    ("wiring", ["systems/irrigation/src"]),
]:
    files = {
        p.as_posix(): p.read_bytes().replace(b"\r\n", b"\n").split(b"#[cfg(test)]")[0]
        for d in dirs
        for p in P(d).rglob("*")
        if p.suffix in (".rs", ".s") and "tests" not in p.parts
    }
    assert metrics(files) == data[key]


def key(v):
    return v["target"], v["role"]


old = {key(v): v for v in load(prev / "recipe.json")["images"]}
now = {key(v): v for v in data["images"]}
assert old.keys() == now.keys() and len(old) == 6
for k, v in now.items():
    x = old[k]
    assert all(v[c] == x[c] for c in ("tx", "fragments", "normalized", "bss", "stack"))
    if x["rx"] != v["rx"]:
        assert (
            k[1] != "gateway"
            and x["rx"][:8] == v["rx"][:8]
            and x["rx"][16:] == v["rx"][16:]
        )
        assert v["hello_address"] == [
            int.from_bytes(bytes.fromhex(r["rx"])[4:8], "little") for r in (x, v)
        ]
    print(k, v["code"] - x["code"], x["rx"] == v["rx"])
    if k[0].startswith("thumb"):
        p = out / ("p9-" + k[1] + ".json")
        trace = load(p)
        assert trace["meta"]["sha256"] == v["sha256"]
        assert (
            trace["meta"]["source"]
            == hashlib.sha256(P("experiments/tools/trace_sp.rs").read_bytes()).hexdigest()
        )
        assert (
            replay(trace["meta"], gzip.decompress(p.with_suffix(".gz").read_bytes()))
            == trace["active"]
            == v["active"]
        )
probe = load(out / "probe.json")
assert len(probe["rejected"]) == 2 and "tt-startup" not in probe["default_composition"]
for mode in ("direct_with_receiver", "routed_with_old_input"):
    rows = probe[mode]
    assert {key(v) for v in rows} == {k for k in old if k[1] != "gateway"}
    for v in rows:
        assert all(v[c] == old[key(v)][c] for c in ("tx", "fragments", "normalized"))
        assert probe["markers"][v["target"]] == dict(
            monitor=["route", "frame"], actuator=["route", "frame"], gateway=["table"]
        )
    print(mode, [v["code"] - old[key(v)]["code"] for v in rows])
assert (out / "host.txt").read_text().count(" ... ok") == 49
print("PASS")
