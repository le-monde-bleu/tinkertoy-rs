"""Check frozen slices and replay current ARM evidence. No emulator required."""

import sys, gzip, subprocess as sp, json
from pathlib import Path as P

sys.path[:0] = ["experiments/tools", "experiments/tools/n21"]
from active_report import replay
from scope import metrics

if not __debug__:
    raise SystemExit("assertions required")
here = P(__file__).parent
out = here / "results"
pin = "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"


def read(p):
    return json.loads(p.read_bytes())


roles = ["monitor", "actuator", "gateway"]
prior = read(here.parent / "compare/results/cost.json")


def cost(old):
    src = {}
    for p in P("systems/irrigation/src").glob("*.rs"):
        text = (
            sp.check_output(["git", "show", pin + ":" + p.as_posix()])
            if old
            else p.read_bytes()
        )
        src[p.stem] = text.decode().splitlines()

    def count(file, *ranges):
        lines = src[file]
        selected = (
            [i for a, b in ranges for i in range(a - 1, b or len(lines))]
            if ranges
            else list(range(len(lines)))
        )
        assert len(selected) == len(set(selected))
        return sum(bool(lines[i].split("//")[0].strip()) for i in selected)

    nodes = {}
    for role in roles:
        if role == "gateway":
            shared = count("lib", (33, None))
            local = count(role, (11, 38), (46, 69), (81, None)) + shared
            wide = count(role) + count("lib", (2, 3), (6, 10), (33, None))
        else:
            shared = count("lib", (11, 32)) + count("event_port", (15, None))
            start = (
                {"monitor": 45, "actuator": 43}
                if old
                else {"monitor": 36, "actuator": 37}
            )[role]
            assert src[role][start - 1].startswith(
                "struct Driver" if old else "const HELLO"
            )
            local = count(role, (11, 13), (start, None))
            wide = count(role) + count("lib", (2, 5), (11, 32)) + count("event_port")
        total = local if role == "gateway" else local + shared
        if old:
            assert (total, wide) == (
                prior[role]["kernel_total"],
                prior[role]["rust_total"],
            )
        nodes[role] = dict(specific=local, kernel=total, with_adapters=wide)
    nodes["kernel_unique"] = sum(nodes[k]["specific"] for k in roles) + (
        count("lib", (11, 32)) + count("event_port", (15, None))
    )
    nodes["wiring_unique"] = sum(count(k) for k in src if k != "protocol")
    return nodes


costs = dict(before=cost(True), after=cost(False))
print(costs)
baseline = read(here.parent / "p1013/results/unified.json")
after = read(out / "recipe.json")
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
    assert metrics(files) == after[key]
    print(key, after[key])


def rows(r):
    return {(x["target"], x["role"]): x for x in r["images"]}


a, b = rows(baseline), rows(after)
assert a.keys() == b.keys() and len(a) == 6
for k, x in a.items():
    y = b[k]
    assert all(
        y[f] == x[f]
        for f in ("tx", "fragments", "rx", "normalized", "code", "bss", "stack")
    ), k
    if k[0].startswith("thumb"):
        name = "p9-" + k[1]
        meta = read(out / (name + ".json"))["meta"]
        assert meta["sha256"] == y["sha256"]
        assert (
            replay(meta, gzip.decompress((out / (name + ".gz")).read_bytes()))
            == y["active"]
        )
        assert all(
            x["active"][f] == y["active"][f] for f in ("kernel", "user", "joint")
        )
probe = read(out / "probe.json")
assert len(probe["rejected"]) == 2 and len(probe["linked"]) == 2
for v in probe["linked"]:
    assert v["rx"] == b[v["target"], "gateway"]["rx"]
    assert probe["markers"][v["target"]] == dict(
        monitor=["event"], actuator=["event"], gateway=["table"]
    )
assert (
    "plain_table_preserves_caller_payload_and_denials ... ok"
    in (out / "host.txt").read_text()
)
text = json.dumps(costs, indent=2) + "\n"
if "--record" in sys.argv:
    (out / "cost.json").write_text(text, newline="\n")
assert read(out / "cost.json") == costs
print("PASS")
