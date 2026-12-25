"""Read-only post-handoff audit. --seal is for recording a new completed campaign."""

from pathlib import Path as P
import sys, hashlib, csv, json, zipfile, re, collections, statistics, random, subprocess

assert __debug__
d = P("results/native/n8")


def read(name):
    return json.loads((d / name).read_bytes())


def rows(name):
    return list(csv.DictReader((d / name).read_text().splitlines()))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record():
    files = subprocess.check_output(
        [
            "git",
            "ls-files",
            "systems",
            "host/contract-check",
            "platforms",
            "src",
            "components",
            "apps",
        ],
        text=True,
    ).splitlines()
    stats = collections.defaultdict(collections.Counter)
    for name in files:
        p = P(name)
        if p.suffix not in (".rs", ".s", ".S"):
            continue
        group = "shared R36"
        if name.startswith("host/"):
            group = "vendor" if "/vendor/" in name else "checker"
        if name.startswith("systems/"):
            group = (
                "build scripts"
                if p.name in ["build.rs", "role-build.rs", "checked.rs"]
                else "assembly"
            )
        lines = [
            s.strip()
            for s in p.read_text("utf8").splitlines()
            if s.strip() and not s.strip().startswith("//")
        ]
        stats[group].update(
            files=1,
            lines=len(lines),
            unsafe_lines=sum(bool(re.search(r"\bunsafe\b", s)) for s in lines),
            asm_lines=sum(bool(re.search(r"\b(?:global_)?asm!", s)) for s in lines),
            assembler=len(lines) if p.suffix != ".rs" else 0,
        )
    (d / "scope.json").write_text(json.dumps(stats, indent=2) + "\n", newline="\n")
    contracts = list(
        csv.DictReader(P("results/native/n1/contracts.csv").read_text().splitlines())
    )
    with (d / "contract-map.csv").open("w", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=[*contracts[0], "scenario", "checks"], lineterminator="\n"
        )
        w.writeheader()
        for x in contracts:
            scenario, checks = {
                "async": ("edge sampler", "producer wire commit loan alarm"),
                "ready": ("lifecycle", "ready frame"),
                "stack": ("lifecycle", "book retire frame"),
            }[x["scope"]]
            w.writerow(dict(x, scenario=scenario, checks=checks))


seal = sys.argv[1:] == ["--seal"]
if seal:
    record()
assert len(rows("contract-map.csv")) == 20
assert len(rows("regression-map.csv")) == 59 and all(
    x["exit"] == "0" for x in rows("regression-map.csv")
)
assert collections.Counter(x["environment"] for x in rows("miri-map.csv")) == {
    "A": 46,
    "C": 22,
}
assert len(rows("n7/coverage.csv")) == 238 and len(rows("n6/sizes.csv")) == 174
assert len(read("n6/prior.json")) == 188 and len(read("n6/previous5.json")) == 112
assert len(rows("n6/invalidations.csv")) == 126 and len(rows("n6/units.csv")) == 280
assert collections.Counter(x["action"] for x in rows("n6/decisions.csv")) == {
    "keep": 542,
    "omit": 40,
}
assert all(
    x["obligation"] in ("ready", "book")
    for x in rows("n6/decisions.csv")
    if x["action"] == "omit"
)
assert len(rows("resources.csv")) == 36
with zipfile.ZipFile(d / "isolation.zip") as z:
    logs = rows("processes.csv")
    assert len(logs) == 48
    for row in logs:
        s = z.read(row["log"])
        assert (
            digest(s) == row["sha256"] and b"AF_INET" not in s and b"execveat(" not in s
        )
        assert (
            sorted(set(re.findall(r'execve\("([^"]+)"', s.decode())))
            == row["executables"].split()
        )
        assert not re.search(r"python|pypy|/py\b", row["executables"], re.I)
    for a in ["arm", "ia32"]:
        assert len(z.read(a + "/source.sha").splitlines()) == 774
        images = {}
        for phase in ["proof", "default", "checked"]:
            images.update(read(phase + "-" + a + ".json"))
        assert len(images) == 22
        for k, v in images.items():
            assert z.read(a + "/" + k + ".sha").decode().split() == [
                v["sha256"],
                k + ".elf",
            ]
        assert (
            images["edge"]["sha256"] == z.read(a + "/edge-warm.sha").decode().split()[0]
        )
        pairs = read("paired-" + a + ".json")
        assert len(pairs) == 31
        for i, r in enumerate(pairs):
            assert (
                r["order"] == ("AB" if i % 2 else "BA")
                and len(r["A"]) == len(r["B"]) == 116
            )
            assert (
                r["Bsha"] == images["edge"]["sha256"]
                and r["Asha"] == read("references.json")[a + "/edge"]["sha256"]
            )
        x, y = ([sum(r[s]) for r in pairs[1:]] for s in "AB")
        delta = [j - i for i, j in zip(x, y)]

        def summary(v):
            return [statistics.median(v), sorted(v)[28]]

        rng = random.Random(8)
        samples = sorted(
            statistics.median(rng.choices(delta, k=30)) for _ in range(10000)
        )
        assert read("timing-" + a + ".json") == dict(
            A=summary(x),
            B=summary(y),
            delta=summary(delta),
            median_ci=[samples[249], samples[9749]],
        )
data = {
    p.relative_to(d).as_posix(): digest(p.read_bytes())
    for p in sorted(d.rglob("*"))
    if p.is_file() and p != d / "manifest.json"
}
if seal:
    (d / "manifest.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")
assert read("manifest.json") == data
print(
    "PASS N8",
    len(data),
    "files, 48 process logs, 44 boots, 59 historical commands, 46+22 Miri, 60 pairs",
)
