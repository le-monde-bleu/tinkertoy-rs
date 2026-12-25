"""Read-only by default. Run from repository root, with the emulator Python dependencies."""

from boot import P, sys, json, sha, hashlib
import csv, gzip, re, collections, active_report

assert __debug__
out = P("results/open-assembly/n10")
base = P("results/native/n8")


def read(p):
    return json.loads(p.read_bytes())


def load(name):
    return read(out / name)


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


record = sys.argv[1:] == ["--record"]


def check(name, obj):
    if record:
        (out / name).write_text(
            json.dumps(obj, indent=2, sort_keys=True) + "\n", newline="\n"
        )
    assert load(name) == obj, name


# Same file boundaries and lexical measures as N9. Include both startup routes.
scope = {}
for line in rows(out.parent / "n9/scope.csv"):
    if line["budget"] == "1":
        scope[line["file"]] = line["scope"]
for p in P("assembly").rglob("*.rs"):
    if "target" not in p.parts:
        scope[p.as_posix()] = "build" if p.name == "link.rs" else "startup"
stats = collections.Counter()
by = collections.Counter()
for f, g in scope.items():
    lines = [
        l.strip()
        for l in P(f).read_text().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]
    by[g] += len(lines)
    stats["lines"] += len(lines)
    stats["runtime"] += len(lines) if g not in ("checker", "build") else 0
    stats["scripts"] += int(g == "build")
    for k, pat in [
        ("traits", r"\bpub\s+(?:unsafe\s+)?trait\s"),
        ("macros", "macro_rules!"),
        ("unsafe", r"\bunsafe\b"),
        ("asm", r"\b(?:global_)?asm!"),
    ]:
        stats[k] += sum(bool(re.search(pat, l)) for l in lines)
    if f.endswith(".s"):
        stats["assembly"] += len(lines)
assert stats["lines"] <= 10423 and stats["unsafe"] == 50 and stats["asm"] == 16
check(
    "budget.json",
    dict(
        totals=stats,
        lines=by,
        delta=stats["lines"] - 9476,
        remaining=10423 - stats["lines"],
    ),
)
print(stats, by)
files = set(scope) | set(load("kit.json")) | {"host/contract-check/evidence.tsv"}
files.update(
    [
        "tools/n5/verify.py",
        "tools/n6/matrix.py",
        "tools/n6/verify6.py",
        "tools/n8/detached.py",
    ]
)
for root in ["examples/n10/water", "tools/n10"]:
    files.update(
        p.as_posix()
        for p in P(root).rglob("*")
        if p.is_file() and not {"target", "__pycache__"}.intersection(p.parts)
    )
check("sources.json", {f: digest(P(f)) for f in files})
assert all(
    not f.startswith(("systems/", "apps/", "sdk/", "examples/"))
    for f in load("kit.json")
)
assert len(load("rejects.json")) == 9
for arch in ("arm", "ia32"):
    assert "E0201" in load("boundary.json")[arch + "-start"]
    assert "missing linker script" in load("boundary.json")[arch + "-linker"]
for k in ("near", "space here/other/nested"):
    for n in ("cistern", "delta-node"):
        for a in ("arm", "ia32"):
            assert load("external.json")[f"{k}/{n}/{a}"]["history"] == [
                [None, "73"],
                [29, "a1"],
                [28, "a0"],
                [30, "a0"],
                [29, "a1"],
            ]
matched = load("matched.json")
if record:
    from boot import board

    symbols = {}
    for key in matched:
        if not key.endswith("-direct"):
            continue
        p = P("target/n10") / key / "monitor.elf"
        assert sha(p) == matched[key]["sha"]
        with p.open("rb") as f:
            table = board.ELFFile(f).get_section_by_name(".symtab")
            symbols[key] = sorted(
                [
                    (s["st_size"], s.name)
                    for s in table.iter_symbols()
                    if s["st_info"]["type"] == "STT_FUNC"
                ],
                reverse=True,
            )
    (out / "symbols.json").write_text(
        json.dumps(symbols, indent=2) + "\n", newline="\n"
    )
assert any("print7service" in n for _, n in load("symbols.json")["legacy-arm-direct"])
assert not any(
    "print7service" in n for _, n in load("symbols.json")["native-arm-direct"]
)
assert len(matched) == 8
for key, rec in matched.items():
    assert rec["trace"].endswith("a1" if key.endswith("ack") else "a0")
    if "-arm-" in key:
        t = load("active.json")[key]
        assert t["meta"]["sha256"] == rec["sha"]
        assert (
            active_report.replay(
                t["meta"], gzip.decompress((out / (key + ".gz")).read_bytes())
            )
            == t["stats"]
        )
assert len(load("n9-boots.json")) == 4 and collections.Counter(
    x["exit"] for x in load("n9-cases.json")
) == {0: 7, 101: 10}
assert all(not any(x.values()) for x in load("exits.json").values())
for g in ["n6", "n7"]:
    for f, h in load(g + "/sha256.json").items():
        assert digest(out / g / f) == h, f
reg = rows(out / "n6/regression.csv")
assert (
    len(reg) == 59
    and len(set(x["group"] for x in reg)) == 18
    and all(x["exit"] == "0" for x in reg)
)
tests = []
for g in ["n6/host.json", "n6/checks.json", "n7/checks.json"]:
    for suite, lines in load(g).items():
        if suite == "n5host.log" or g != "n6/host.json" and "miri" not in suite:
            continue
        for line in lines:
            if line.startswith("test ") and (
                line.endswith(" ... ok") or " ... depth=" in line
            ):
                tests.append(
                    (
                        "A" if g == "n6/host.json" and suite != "n5miri.log" else "C",
                        suite,
                        line[5:].split(" ...")[0],
                        "ok",
                    )
                )
assert len(tests) == 68 and sorted(tests) == sorted(
    tuple(x.values()) for x in rows(base / "miri-map.csv")
)
pin = (out / "n6/observed.tsv").read_text()
assert pin == P("host/contract-check/evidence.tsv").read_text()
assert (
    len(pin.splitlines()) == 9
    and pin.splitlines()[0] in (out / "stale.txt").read_text()
)
for line in pin.splitlines()[1:]:
    target, pair, image, h = line.split()
    a = "arm" if target.startswith("thumb") else "ia32"
    p = out / "n6" / f"{a}-{pair}.json"
    assert digest(p) == h and read(p)["sha256"] == image
changes = {}


def compare(key, x, y):
    if x != y:
        changes[key] = [x, y]


for g in ["n6", "n7"]:
    if g == "n6":
        for x, y in zip(
            rows(base / g / "sizes.csv"), rows(out / g / "sizes.csv"), strict=True
        ):
            keys = "arch role case mode features guards trace".split()
            assert all(x[k] == y[k] for k in keys)
            compare(
                "/".join([g] + [x[k] for k in keys[:4]]),
                [x[k] for k in ("file", "static_or_loaded", "msp", "task")],
                [y[k] for k in ("file", "static_or_loaded", "msp", "task")],
            )
    else:
        for k, v in load("n7/images.json").items():
            compare(g + "/" + k, read(base / g / "images.json")[k]["sizes"], v["sizes"])
coverage = rows(out / "n7/coverage.csv")
assert len(coverage) == 238 and sum(r["result"] == "plan" for r in coverage) == 222
assert len(rows(out / "n6/sizes.csv")) == 174 and len(load("n7/images.json")) == 26
assert (
    all(r["status"] == "ok" for r in rows(out / "n6/units.csv"))
    and len(rows(out / "n6/units.csv")) == 280
)
assert len(load("n6/prior.json")) == 188 and len(load("n6/previous5.json")) == 112
for k, v in load("n4.json").items():
    old = read(P("results/native/n4/images.json"))[k]
    assert (
        v["trace"] == old["trace"] and v["sha256"] == load("n6/prior.json")["N4/" + k]
    )
    compare("n4/" + k, old["sizes"], v["sizes"])
assert len(load("n4.json")) == 112
check("changes.json", changes)
check(
    "manifest.json",
    {
        p.relative_to(out).as_posix(): sha(p)
        for p in out.rglob("*")
        if p.is_file() and p != out / "manifest.json"
    },
)
print(
    "PASS N10",
    len(load("manifest.json")),
    "files, 68 Miri identities, 8 external boots, 13 rejections, 8 controls, 4 stack traces",
    changes,
)
