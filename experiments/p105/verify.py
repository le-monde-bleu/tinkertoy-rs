"""Offline consistency checks from the checkout root. No emulator needed."""

import gzip, hashlib, json, sys
from pathlib import Path as P

sys.path[:0] = ["experiments/tools", "experiments/tools/n21"]
from active_report import RECORD, replay
from scope import metrics

if not __debug__:
    raise RuntimeError("run without -O")
root = P("experiments/p105/results")
base = P("experiments/p10/results")


def load(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


old = load(base / "inputs.json")
changes = {k: digest(P(k)) for k, h in old.items() if digest(P(k)) != h}
if sys.argv[1:] == ["--freeze"]:
    (root / "delta.json").write_text(json.dumps(changes, indent=2) + "\n")
assert changes == load(root / "delta.json")
assert set(changes) == {
    "modules/src/scheduler/assembly.rs",
    "systems/irrigation/src/lib.rs",
    "systems/irrigation/src/gateway.rs",
    "systems/irrigation/tests/roles.rs",
}
assert load(root / "probes.json") == load(base / "p96-check.json")
assert (root / "host.txt").read_text().count(" ... ok") == 34
assert (root / "miri.txt").read_text().count(" ... ok") == 4
report = load(base / "report.json")
expected = load(base / "uart.json")["traces"]["gateway"]["normalized_sha256"]
for name in "baseline lean single idle narrow words direct buffer linked final".split():
    d = root / name
    stats = load(d / "stats.json")
    s = load(d / "stack.json")
    raw = gzip.decompress((d / "stack.gz").read_bytes())
    assert s["meta"]["sha256"] == stats["arm"]["sha256"]
    assert json.loads(json.dumps(replay(s["meta"], raw))) == s["active"]
    a = s["active"]
    lo, size = s["meta"]["stacks"]["irq"]
    startup = max(
        lo + size - msp
        for seq, prev, pc, sp, msp, psp, x in RECORD.iter_unpack(raw[:-8])
        if seq < a["first"] and lo <= msp <= lo + size
    )
    for arch in ("arm", "ia"):
        prior = report["images"][arch + "/current/gateway"]
        item = stats[arch]
        assert item["rx_sha256"] == expected and item["stacks"] == prior["stacks"]
        if name == "baseline":
            assert item["code"] == prior["image" if arch == "arm" else "file"]
    if name == "final":
        for k, h in stats["source_sha256"].items():
            assert h == digest(P("systems/irrigation/src") / k)
        assert startup < 120 and a["joint"] <= 1040
        assert not any("core3fmt" in k for k, n in stats["arm"]["functions"])
    print(
        name,
        stats["arm"]["code"],
        stats["ia"]["code"],
        stats["arm"]["bss"],
        startup,
        s["water"][0],
        a["kernel"],
        a["user"],
        a["joint"],
    )
for scope in ["core", "wiring"]:
    files = report["counts"][scope]["inputs"]
    data = {
        k: P(k).read_bytes().replace(b"\r\n", b"\n").split(b"#[cfg(test)]")[0]
        for k in files
    }
    print(scope, metrics(data))
