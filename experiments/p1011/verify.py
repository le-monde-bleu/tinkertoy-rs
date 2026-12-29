"""Check archived evidence and print paired measurements. No builds."""

import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("enable Python assertions")
here = Path(__file__).parent


def load(name):
    return json.loads((here / (name + ".json")).read_bytes())


a, b = load("before"), load("after")
assert (
    a["sources"]
    == json.loads((here.parent / "p1010/after.json").read_bytes())["sources"]
)
assert {k for k in a["sources"] if a["sources"][k] != b["sources"][k]} == {
    "foundation/common/port.rs",
    "foundation/common/lib.rs",
    "foundation/arm/switch.s",
    "foundation/ia32/boot.s",
}
assert load("prune") == json.loads((here.parent / "p1010/prune.json").read_bytes())
assert len(load("p2")["results"]) == len(load("p7")) == len(load("p8")) == 4
assert len(load("uart")["results"]) == 6
for x, y in zip(a["runs"], b["runs"], strict=True):
    for k in ("target", "bin", "output", "markers", "stacks"):
        assert x.get(k) == y.get(k), k
    print(
        x["target"], x.get("bin", "field"), x["code"], y["code"], x["state"], y["state"]
    )

a, b = load("lcs-before"), load("lcs-after")
assert a["rustc"] == b["rustc"]
for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
    old, new = a[target], b[target]
    assert old["edges"] == new["edges"] and new["edges"]["tt-startup"] == []
    assert len(new["expanded_hits"]) == 16
    assert {k for k, v in new["expanded_hits"].items() if v} == {"tt-startup"}
    assert set(new["images"]) == {"monitor", "actuator", "gateway"}
    for name, y in new["images"].items():
        x = old["images"][name]
        assert x["total"] == x["tcb"] and y["trusted"] == ["tt-startup"]
        assert x["stacks"] == y["stacks"]
        for r in (x, y):
            assert sum(r["files"].values()) == sum(r["bycrate"].values()) == r["total"]
            assert sum(r["bycrate"].get(k, 0) for k in r["trusted"]) == r["tcb"]
        print(
            target,
            name,
            x["tcb"],
            y["tcb"],
            y["total"],
            y["percent"],
            x["code"],
            y["code"],
            x["bss"],
            y["bss"],
        )
