"""Reconcile the P23 Table VI line ledger and count all eight clients."""

import csv, json, io, re, tarfile, subprocess as sp
from pathlib import Path as P

assert __debug__
base = "9f2c465d1caba2955d925551ff6b18c5fa7cf9fd"
out = P("experiments/p24/results")
prev = P("experiments/p23/results")
old = json.loads((prev / "cost.json").read_text())["after"]
exec(
    "def stats("
    + P("experiments/p22/audit.py")
    .read_text()
    .split("def stats(")[1]
    .split("roles =")[0]
)
sp.run(
    ["git", "diff", "--quiet", base, "--", "modules", "composition", "foundation"],
    check=True,
)
with tarfile.open(
    fileobj=io.BytesIO(sp.check_output(["git", "archive", base, "apps", "systems"]))
) as archive:
    before = {
        m.name: archive.extractfile(m).read().decode().splitlines()
        for m in archive
        if m.name.endswith(".rs")
    }
after = {
    x.as_posix(): x.read_text(encoding="utf8").splitlines()
    for d in ("apps", "systems")
    for x in P(d).rglob("*.rs")
}
roles = "monitor actuator gateway sampler pipeline lifecycle thermal edge".split()


def measure(data):
    def count(paths):
        return stats("\n".join(line for p in sorted(paths) for line in data[p]))

    systems, apps, entries = set(), set(), set()
    clients = {}
    for name in roles:
        root = f"systems/{name}/src/"
        entries.add(root + "main.rs")
        s = {x for x in data if x.startswith(root)}
        a = {x for x in data if x.startswith(f"apps/{name}/src/")}
        if name in ("actuator", "monitor"):
            s.update(("systems/shared/event_port.rs", "systems/shared/wire/src/lib.rs"))
        if name in ("edge", "thermal"):
            s.add("systems/shared/alarm.rs")
        if name in ("edge", "pipeline"):
            s.add("systems/shared/stages/src/lib.rs")
        apps.update(a)
        systems.update(s)
        clients[name] = dict(app=count(a)["loc"], system=count(s)["loc"])
    return dict(
        clients=clients,
        entry=count(entries),
        systems=count(systems),
        apps=count(apps),
        total=count(apps | systems),
    )


results = dict(base=base, before=measure(before), after=measure(after))
for k in ("entry", "systems"):
    assert results["before"][k] == old[k]
# Worker loop and worker-only import are outside the P23 assembly ledger.
gw = "systems/gateway/src/main.rs"
assert before[gw][:13] + before[gw][15:74] == after[gw][:72]
assert before[gw][108:] == after[gw][105:]
with (out / "lines.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["role", "file", "P23", "P24", "category", "mode"])
    for row in csv.DictReader((prev / "lines.csv").read_text().splitlines()):
        if row["version"] != "after":
            continue
        path = row["file"]
        i = int(row["line"])
        if path != gw:
            assert before[path] == after[path]
        j = i if path != gw or i < 14 else i - 2 if i < 75 else i - 3
        assert before[path][i - 1] == after[path][j - 1], (path, i, j)
        w.writerow([row["role"], path, i, j, row["category"], row["mode"]])
results["unchanged_assembly"] = {
    k: old[k] for k in ("independent", "edits", "framework", "foundation")
}
(out / "cost.json").write_text(json.dumps(results, indent=2) + "\n", newline="\n")
for k in ("before", "after"):
    print(results[k])
with (out / "resources.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("target role mode P23 P24 delta memory23 memory24 state stacks".split())
    for a, b in zip(
        *(json.loads((out / (v + ".json")).read_text()) for v in ("before", "after")),
        strict=True,
    ):
        arm = a["target"].startswith("thumb")
        k = "flash" if arm else "file"
        for field in (
            "role",
            "target",
            "mode",
            "state",
            "stacks",
            "rx",
            "tx",
            "output",
            "normalized",
        ):
            assert a.get(field) == b.get(field), field
        for field in (".data", ".bss"):
            assert a["sections"].get(field) == b["sections"].get(field)
        w.writerow(
            [
                "ARM" if arm else "IA32",
                a["role"],
                a["mode"],
                a[k],
                b[k],
                b[k] - a[k],
                a["memory"],
                b["memory"],
                a["state"],
                a["stacks"],
            ]
        )


def read(name):
    return json.loads((out / (name + ".json")).read_text())


assert len(read("before")) == len(read("after")) == 20
assert len(read("host")) == 77 and len(read("swaps")) == 14
assert "8 passed" in (out / "isolated.txt").read_text()
assert (
    sum(
        map(
            int,
            re.findall(r"ok. (\d+) passed; 0 failed", (out / "miri.txt").read_text()),
        )
    )
    == 13
)
for target in {x["target"] for x in read("after")}:
    b = read("boundary")[target]
    assert len(b["images"]) == 10
    assert [k for k, v in b["expanded"].items() if v] == ["tt-startup"]
    for row in read("after"):
        if row["target"] != target:
            continue
        name = row["role"]
        if name == "gateway":
            name = {"boot": "word", "boot,batch": "gateway", "boot,batch-copy": "copy"}[
                row["mode"]
            ]
        img = b["images"][name]
        assert img["tcb"] > 0
        assert bool(row["pool"]) == (name in ("gateway", "copy", "sampler", "edge"))
print("P24 OK")
