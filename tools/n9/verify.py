"""Read-only by default. --record imports a completed N9 experiment."""

import csv, hashlib, json, re, sys, subprocess
from pathlib import Path as P

assert __debug__ and sys.argv[1:] in ([], ["--record"])
d = P("results/open-assembly/n9")
work = P("target/n9")


def load(f):
    return json.loads(f.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, v):
    p.write_text(json.dumps(v, sort_keys=True, indent=2) + "\n", newline="\n")


def rows(f):
    return list(csv.DictReader((d / f).read_text().splitlines()))


def source():
    return {
        p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in sorted(P("tools/n9").rglob("*"))
        if p.is_file()
        and p.suffix in (".ps1", ".py", ".rs", ".toml")
        and "target" not in p.parts
    }


record = len(sys.argv) > 1
subprocess.run([sys.executable, "-B", "tools/n8/verify.py"], check=True)
base = load(d / "base.json")
assert sha(P("results/native/n8/manifest.json")) == base["manifest"]
assert base["commit"] == "f0f9c7a2eb5887b6dd91466b1f09bbb675dbe208"
budget = load(d / "budget.json")
scope = rows("scope.csv")
assert sum(int(r["lines"]) for r in scope) == 11442
assert sum(int(r["lines"]) for r in scope if int(r["budget"])) == budget["B"] == 9476
assert budget["maximum"] == budget["B"] * 11 // 10
assert len(rows("inventory.csv")) == budget["lexical_candidates"]
assert len(rows("dependencies.csv")) == budget["manifest_edges"]
for path, n in zip(
    [
        "regression-map.csv",
        "miri-map.csv",
        "n7/coverage.csv",
        "n6/decisions.csv",
        "n6/invalidations.csv",
        "contract-map.csv",
    ],
    [59, 68, 238, 582, 126, 20],
):
    groups = [r for r in rows("baseline.csv") if r["path"] == path]
    assert sum(int(r["rows"]) for r in groups) == n
    assert {r["sha256"] for r in groups} == {sha(P("results/native/n8") / path)}
if record:
    src = P((work / "bundle").read_text().strip())
    kit = {
        p.relative_to(src).as_posix(): sha(p)
        for p in (src / "kit").rglob("*")
        if p.is_file()
    }
    assert kit == {
        n.replace("\\", "/"): h.lower()
        for h, n in (
            l.split(" ", 1) for l in (work / "kit.txt").read_text().splitlines()
        )
    }
    for f in P("tools/n9/reservoir").rglob("*"):
        if f.is_file():
            assert sha(f) == sha(src / f.relative_to("tools/n9"))
    save(d / "kit.json", kit)
    save(d / "cases.json", load(work / "cases.json"))
    save(
        d / "tests.json",
        {
            name: [
                l
                for l in (work / (name + ".log")).read_text().splitlines()
                if l.startswith("test tests::")
            ]
            for name in ["host", "direct-host", "miri"]
        },
    )
    for k, v in load(d / "boots.json").items():
        assert sha(work / (k + ".elf")) == v["sha256"]
cases = {r["case"]: r for r in load(d / "cases.json")}
assert len(cases) == 17
for k, v in load(d / "tests.json").items():
    assert (
        cases[k]["exit"] == 0 and len(v) == 4 and all(l.endswith(" ... ok") for l in v)
    )
images = load(d / "boots.json")
assert len(images) == 4
for a, t in [("arm", 1), ("ia32", 2)]:
    for case, reason in [
        ("marker", "unknown role"),
        ("name", "assertion failed: matches!"),
        ("drift", "host-target connection mismatch"),
        ("swap", "E0308"),
        ("prune", "unregistered provider cannot request omission"),
    ]:
        r = cases[a + "-" + case]
        assert r["exit"] == 101 and reason in r["observed"], r
    for case, end in [("direct", "a0"), ("ack", "a1")]:
        k = a + "-" + case
        assert cases[k]["exit"] == 0 and images[k]["uart"].endswith(end)
        assert re.fullmatch("[0-9a-f]{64}", images[k]["sha256"])
        edge = [2, 3, t] if case == "ack" else [0, 0, t]
        assert str([[1, 2, t], edge]) in cases[k]["observed"]
files = {
    p.name: sha(p)
    for p in sorted(d.iterdir())
    if p.is_file() and p.name != "manifest.json"
}
manifest = dict(data=files, tools=source())
if record:
    save(d / "manifest.json", manifest)
assert load(d / "manifest.json") == manifest
print(
    "PASS N9: 4 external boots, 10 expected build rejections, 8 host + 4 Miri, B=9476"
)
