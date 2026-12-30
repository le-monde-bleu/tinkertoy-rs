"""Offline comparison using P21's source boundaries and paired release builds."""

from pathlib import Path as P
import json, re, subprocess as sp, hashlib

if not __debug__:
    raise RuntimeError
base = "85fa0f2ddc40becaf8ee5945a754085703c2854b"
out = P("experiments/p22/results")


def read(name):
    return json.loads((out / (name + ".json")).read_bytes())


def pinned(path):
    return sp.check_output(["git", "show", base + ":" + path]).decode()


def stats(data):
    lines = [s.split("//")[0].strip() for s in data.splitlines()]
    lines = [s for s in lines if s]
    text = "\n".join(lines)
    # Exclude impl ... for ... and match/route arms from control keywords.
    return dict(
        loc=len(lines),
        body=sum(
            not s.startswith(("use ", "pub use "))
            and not re.fullmatch(r"[{}(),;\s]+", s)
            for s in lines
        ),
        decisions=len(re.findall(r"\b(?:if|while|match|loop)\b|^for\s", text, re.M)),
        aliases=len(re.findall(r"^(?:pub )?type ", text, re.M)),
        functions=len(re.findall(r"\bfn \w+", text)),
    )


roles = "monitor actuator gateway sampler pipeline lifecycle thermal edge".split()


def source(paths):
    return "\n".join(p.read_text(encoding="utf8") for p in sorted(paths))


sp.run(
    [
        "git",
        "diff",
        "--quiet",
        base,
        "--",
        "foundation",
        "modules",
        "composition",
        "apps",
    ],
    check=True,
)
files = set()
new = {}
for n in roles:
    root = P("systems", n, "src")
    entry = root / "main.rs"
    selection = set(root.glob("*.rs"))
    if n in ("monitor", "actuator"):
        selection.update(
            map(P, ("systems/shared/event_port.rs", "systems/shared/wire/src/lib.rs"))
        )
    if n in ("thermal", "edge"):
        selection.add(P("systems/shared/alarm.rs"))
    if n in ("pipeline", "edge"):
        selection.add(P("systems/shared/stages/src/lib.rs"))
    assert "tt_startup::install!" in entry.read_text()
    new[n] = dict(entry=stats(source([entry]))["loc"], **stats(source(selection)))
    files.update(selection)
assert not re.search(r"\bunsafe\b", source(files))
new["unique"] = stats(source(files))
previous = json.loads(pinned("experiments/p21/results/summary.json"))["after"]


def manifest(s):
    return sum(bool(x.split("#")[0].strip()) for x in s.splitlines())


old_toml = sum(
    manifest(pinned("systems/" + n + "/Cargo.toml"))
    for n in ("irrigation", "sampler", "workloads", "mixed")
)
manifests = [
    P("systems", n, "Cargo.toml")
    for n in roles + ["mixed", "shared/wire", "shared/stages"]
]
toml = sum(manifest(source([p])) for p in manifests)


def key(x):
    return x["target"], (
        "word" if x["role"] == "gateway" and not x["pool"] else x["role"]
    )


def index(rows):
    z = {key(x): x for x in rows}
    assert len(z) == len(rows) == 18
    return z


before = index(read("before"))
paired = index(read("paired"))
runs = index(read("after"))
ref = index(json.loads(pinned("experiments/p21/results/after.json")))


def compare(x, y):
    for f in ("normalized", "tx", "output", "stacks"):
        if f in y:
            assert x[f] == y[f], (key(x), f)


for k, x in runs.items():
    compare(x, ref[k])
    for z in (before[k], paired[k], ref[k]):
        assert (
            x["stacks"] == z["stacks"]
            and x["sections"][".bss"] == z["sections"][".bss"]
        )
        assert sorted(x["pool"].values()) == sorted(z["pool"].values())
    if k[0].startswith("thumb"):
        assert x["flash"] == paired[k]["flash"]
    else:
        assert x["sections"][".text"] == paired[k]["sections"][".text"]
isolated = read("isolated")
for n in roles:
    x = isolated[n]
    assert key(x)[1] == n and x["sections"] == paired[key(x)]["sections"]
deps = read("dependencies")
assert set(deps) == set(roles)
for n, d in deps.items():
    assert not set(d) & {"tt-" + other for other in roles + ["smoke", "mixed"]}
    assert {
        p
        for p in isolated[n]["sources"]
        if p.startswith("systems/") and not p.startswith("systems/shared/")
    } == {"systems/" + n}
    assert {P(p).name for p in isolated[n]["sources"] if p.startswith("apps/")} == (
        {n, "thermal", "sampler"} if n == "edge" else {n}
    )
assert len(read("host")) >= 72
for case, diagnostic in [("Wake", "Route<Wake>"), ("Fits", "Fits<4, 1>")]:
    assert any(diagnostic in line for line in read("rejected")[case])
swaps = read("swaps")
expected = json.loads(pinned("experiments/p21/results/swaps.json"))


def variant(x):
    return key(x), x["change"]


assert len(swaps) == len(set(map(variant, swaps))) == 20
assert set(map(variant, swaps)) == set(map(variant, expected))
for x in swaps:
    compare(x, ref[key(x)])
rows = []
for k, x in before.items():
    y = paired[k]
    rows.append(
        dict(
            target=k[0],
            role=k[1],
            file=[x["file"], y["file"]],
            memory=[x["memory"], y["memory"]],
            bss=y["sections"][".bss"],
            stacks=y["stacks"],
            delta={
                s: y["sections"][s] - v
                for s, v in x["sections"].items()
                if y["sections"][s] != v
            },
        )
    )
report = dict(
    base=base,
    previous=previous,
    current=new,
    manifest=[old_toml, toml],
    entry=[sum(m[n]["entry"] for n in roles) for m in (previous, new)],
    sizes=rows,
    hashes={
        p.as_posix(): hashlib.sha256(source([p]).encode()).hexdigest()
        for p in sorted(files | set(manifests))
    },
)
(out / "summary.json").write_text(
    json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
)
print(report["entry"], report["manifest"], previous["unique"], new["unique"])
print("PASS: 8 isolated builds, 18 runs, 18 pairs, 20 swaps, 2 rejections")
