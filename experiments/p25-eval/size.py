"""Paired physical source manifest, Table VI and LCS on the actual comparison tree."""

from pathlib import Path as P
from collections import Counter
import csv, hashlib, json, sys, re, subprocess as sp

assert __debug__
w = P(sys.argv.pop(1)).resolve()
out = w / "out"
sys.path.insert(0, "experiments/p22-cost")
import count as c

cpp = c.vi.ref
pin = json.loads((out / "inputs.json").read_text())["pin"]


def put(k, data):
    (out / (k + ".json")).write_text(json.dumps(data, indent=2) + "\n", newline="\n")


def code(p):
    return p.read_bytes().decode("utf-8-sig", "replace").replace("\r\n", "\n")


def sloc(p):
    s = re.sub(r"/\*.*?\*/", "", code(p), flags=re.S)
    return sum(bool(x.split("//")[0].strip()) for x in s.splitlines())


roles = ["monitor", "actuator", "gateway"]
folders = ["Moisture", "Actuator", "Gateway"]
data = {}
for i, (n, f) in enumerate(zip(roles, folders)):
    data["cpp-" + n] = c.extract(
        n, True, cpp / ("Kernel-" + f) / "Sources", c.vi.cpp_ranges(i)
    )[0]
    data[n] = {}
ledger = P("experiments/p24/results/lines.csv")
lines = {}
for n, f, _, i, cat, mode in list(csv.reader(ledger.read_text().splitlines()))[1:]:
    if f not in lines:
        baseline = (
            sp.check_output(["git", "show", "2bb2135c:" + f]).decode().splitlines()
        )
        lines[f] = code(w / f).splitlines()
        assert baseline == lines[f], f
    i = int(i)
    data[n][f, i] = (
        c.vi.codes[c.vi.categories.index(cat)],
        lines[f][i - 1].split("//")[0].strip(),
        mode,
    )
for mode in ["batch", "word"]:
    data[mode] = {k: v for k, v in data["gateway"].items() if v[2] in ("common", mode)}
with (out / "assembly.csv").open("w", newline="") as file:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(["node", "source", "line", "component", "mode"])
    for n, d in data.items():
        for (f, i), (cat, _, m) in d.items():
            writer.writerow([n, f, i, c.vi.categories[c.vi.codes.index(cat)], m])
edits = {
    a + "->" + b: c.delta(data[a], data[b])[0]
    for a, b in [
        ("cpp-monitor", "cpp-actuator"),
        ("cpp-monitor", "cpp-gateway"),
        ("monitor", "actuator"),
        ("monitor", "batch"),
        ("monitor", "word"),
        ("monitor", "gateway"),
        ("word", "batch"),
    ]
}
a = dict(
    pin=pin,
    columns=c.vi.categories,
    independent={n: len(d) for n, d in data.items()},
    components={
        n: [sum(v[0] == tag for v in d.values()) for tag in c.vi.codes]
        for n, d in data.items()
    },
    edit_columns=["shared", "retained", "added", "removed"],
    edits=edits,
)
print(a)
put("assembly", a)
# Reuse the existing C++ broad-node audit and actual target layout probe.
# Substitute the reconciled per-file P25 lines for obsolete P22 spans.
src = P("experiments/compare/source.py").read_text()
src = (
    src[: src.index("    # Physical kernel-side")]
    + """    slices = {r:{} for r in roles}
"""
    + src[src.index("    shared =") :]
)
src = src.replace(
    "        narrow = {}", "        narrow = dict(Counter(f for f,i in data[role]))"
)
src = src.replace(', "controller": src / "controller.rs"', "")
sys.argv = [sys.argv[0], str(w)]
exec(src, dict(roles=roles, Counter=Counter, data=data))
manifest = {}


def files(label, root, paths):
    items = manifest[label] = {}
    for p in sorted(set(paths)):
        if not p.is_file() or p.suffix.lower() not in (
            ".s",
            ".c",
            ".h",
            ".cpp",
            ".hpp",
            ".rs",
            ".inc",
        ):
            continue
        items[p.relative_to(root).as_posix()] = [
            sloc(p),
            hashlib.sha256(p.read_bytes()).hexdigest(),
        ]
    assert items, label


def tree(label, root, parts, skip=()):
    files(
        label,
        root,
        [
            p
            for d in parts
            for p in (root / d).rglob("*")
            if not set(p.parts) & set(skip)
        ],
    )


tree(
    "cpp-library",
    cpp,
    [
        "Architecture/ARM",
        "Runtime/ARM",
        "Execution/Sources",
        "Scheduler/Sources",
        "MemoryAllocator/Sources",
        "TinkerLibrary/TinkerLibrary",
    ],
    ["doctest.h", "TestSuite.hpp"],
)
for f, n in zip(folders, roles):
    tree("cpp-" + n, cpp, ["Kernel-" + f + "/Sources"], ["CMSIS"])
tree(
    "p25-library",
    w,
    ["modules/src", "composition/src", "foundation"],
    ["link.rs", "tests"],
)
tree("apps", w, ["apps/" + n + "/src" for n in roles])
tree("systems", w, ["systems/" + n + "/src" for n in roles])
files(
    "shared",
    w,
    [w / "systems/shared/event_port.rs", w / "systems/shared/wire/src/lib.rs"],
)
files("rtos-common", w, [w / "rtos/tasks.rs", w / "rtos/protocol.rs"])
for n in ["free", "zephyr"]:
    files(n + "-glue", w, [w / ("rtos/" + n + ".c")])
r = w / "target/rtos"
f = r / "freertos"
files(
    "freertos-units",
    f,
    [
        f / s
        for s in ("tasks.c", "list.c", "event_groups.c", "portable/GCC/ARM_CM3/port.c")
    ],
)
z = next(r.glob("zephyr-6*"))
for n in roles:
    units = []
    for ln in (r / ("z-" + n) / "build.ninja").read_text().splitlines():
        if not ln.startswith("build ") or ".obj:" not in ln:
            continue
        for token in ln.replace("$:", ":").split():
            path = P(token)
            if path.is_relative_to(z) and path.is_file():
                units.append(path)
    files("zephyr-units-" + n, z, units)
    assert "kernel/sched.c" in manifest["zephyr-units-" + n]
config = {}
for name in ("FreeRTOSConfig.h", "free.ld", "prj.conf", "CMakeLists.txt"):
    path = w / "rtos" / name
    config[name] = (
        sloc(path)
        if name.endswith((".h", ".ld"))
        else sum(bool(l.split("#")[0].strip()) for l in code(path).splitlines())
    )
sizes = {k: sum(row[0] for row in v.values()) for k, v in manifest.items()}
print(sizes)
put("sizes", dict(lines=sizes, config=config, files=manifest))
