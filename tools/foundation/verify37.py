"""Verify the archive without rebuilding, or record after running the probes."""

from pathlib import Path
import csv, json, hashlib, sys, subprocess as sp, statistics
from collections import Counter

root = Path.cwd()
out = root / "results/foundation/r37"
src = root / "tools/foundation"


def data(name):
    return json.loads((out / name).read_bytes())


def rows(name):
    return list(csv.DictReader((out / name).read_text(encoding="utf8").splitlines()))


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check():
    base = data("baseline.json")
    assert base["base"] == "6ab3f0e4372546619b2c816e57063401ff15431b"
    assert base["archive"] == digest(root / "results/paper/r36/sha256.json")
    assert (
        sp.check_output(["git", "rev-parse", base["base"] + "^{tree}"]).decode().strip()
        == base["tree"]
    )
    inv = rows("inventory.csv")
    assert [
        sum(int(r[f]) for r in inv)
        for f in "code blocks functions impl block_lines broad_lines".split()
    ] == [8361, 43, 6, 1, 57, 89]
    assert len(rows("sites.csv")) == 51
    assert len(rows("budget.csv")) == 56
    entry = rows("entry.csv")
    assert len(entry) == 7 and all(int(r["measured_save"]) == 32 for r in entry)
    assert {r["sha256"] for r in entry} == {r["elf"] for r in rows("stacks.csv")}
    assert len(rows("frames.csv")) == 288
    assert Counter((r["arch"], r["blocked"]) for r in rows("frames.csv")) == {
        (a, k): v for a in ("arm", "ia32") for k, v in [("True", 18), ("False", 126)]
    }
    assert len(rows("exhaustion.csv")) == 12
    assert data("host.json")["passed"] == 80 and data("host.json")["ignored"] == 0
    ops = rows("operations.csv")
    assert len(ops) == data("probe.json")["operations"] == 5796
    seen = set()
    for r in rows("summary.csv"):

        def key(t):
            return (t["arch"], t["method"], t["slots"])

        assert key(r) not in seen
        seen.add(key(r))
        actual = [o for o in ops if key(o) == key(r)]
        assert all(o["state_bytes"] == r["state_bytes"] for o in actual)
        valid = [o for o in actual if o["ok"] == "1"]
        guarded = r["method"].startswith("g_")
        assert len(valid) == int(r["slots"]) * (6 if guarded else 3)
        for field, op in [
            ("median_take", "take"),
            ("median_put_or_detach", "detach" if guarded else "put"),
        ]:
            assert float(r[field]) == statistics.median(
                int(o["instruction_hooks"]) for o in valid if o["op"] == op
            )
        for field, metric in [
            ("max_hooks", "instruction_hooks"),
            ("max_sp", "sp_bytes"),
        ]:
            assert int(r[field]) == max(int(o[metric]) for o in valid)
    assert len(seen) == 88
    print("R37 semantic readback PASS")


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in ([], ["--record"])
    check()
    files = sorted(
        [
            *src.glob("*.py"),
            *src.glob("*.rs"),
            *out.glob("*.csv"),
            *out.glob("*.json"),
            root / ".gitattributes",
        ]
    )
    manifest = {
        p.relative_to(root).as_posix(): digest(p)
        for p in files
        if p != out / "sha256.json"
    }
    if "--record" in sys.argv:
        (out / "sha256.json").write_text(
            json.dumps(manifest, indent=2) + "\n", newline="\n"
        )
    assert data("sha256.json") == manifest
    print("R37 snapshot PASS", len(manifest))
