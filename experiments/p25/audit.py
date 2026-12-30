"""Source-site audit of the P24/P25 trees, not dynamic invocation counts."""

from pathlib import Path as P
from collections import Counter
import subprocess as sp, tarfile, json, re, csv, io

assert __debug__
base = "2bb2135c9e3e8064f1a790f341790b5ee81f4450"
out = P("experiments/p25/results")
out.mkdir(exist_ok=True)
roots = "apps systems foundation modules composition".split()
sp.run(["git", "diff", "--quiet", base, "--", *roots[2:]], check=True)
with tarfile.open(
    fileobj=io.BytesIO(sp.check_output(["git", "archive", base, *roots]))
) as ar:
    before = {
        m.name: ar.extractfile(m).read().decode().splitlines()
        for m in ar
        if m.name.endswith(".rs")
    }
after = {
    x.as_posix(): x.read_text(encoding="utf8").splitlines()
    for r in roots
    for x in P(r).rglob("*.rs")
}
cost = P("experiments/p24/cost.py").read_text()
exec(
    "def stats("
    + P("experiments/p22/audit.py")
    .read_text()
    .split("def stats(")[1]
    .split("roles =")[0]
)
exec(
    "roles="
    + cost.split("\nroles =")[1]
    .split("results =")[0]
    .replace(
        "        apps.update(a)",
        """        if name in ("pipeline","sampler","lifecycle") and "systems/shared/decimal.rs" in data:
            s.add("systems/shared/decimal.rs")
        apps.update(a)""",
    )
)
prior = json.loads(P("experiments/p24/results/cost.json").read_text())
assert measure(before) == prior["after"]
assert measure(after)["systems"]["loc"] >= 900


def sites(src):
    # In these trees test-only modules/functions start with a standalone attribute.
    tests = False
    gate = False
    for i, line in enumerate(src, 1):
        s = line.split("//")[0].strip()
        if s in ("#[test]", "#[cfg(test)]"):
            tests = True
        if s == '#[cfg(feature = "acceptance")]':
            gate = True
        for m in re.finditer(
            r"\b((?:debug_)?assert(?:_eq|_ne)?|panic|unreachable|todo|unimplemented)!",
            s,
        ):
            yield i, m[1], s, tests, gate
            gate = False
        if line == "}":
            tests = False
    assert not gate


def category(path, n, test, gate):
    if test or "/tests/" in path:
        return "test"
    if path.startswith(("systems/smoke/", "systems/mixed/")):
        return "fixture"
    if path.endswith("/link.rs"):
        return "build"
    if gate:
        return "acceptance"
    if path.startswith(("apps/", "systems/")):
        return "workload"
    if path.startswith("foundation/"):
        return "machine"
    if path.startswith("composition/") or path.startswith(
        ("modules/src/syscall", "modules/src/dispatcher")
    ):
        return "assembly"
    return "module"


results = {"base": base, "framework": prior["unchanged_assembly"]["framework"]}
with (out / "sites.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["version", "file", "line", "class", "macro", "opening"])
    for version, data in [("P24", before), ("P25", after)]:
        tally = Counter()
        for path, src in sorted(data.items()):
            for n, macro, s, test, gate in sites(src):
                group = category(path, n, test, gate)
                assert not macro.startswith("debug_"), (path, n)
                if version == "P25" and group in ("acceptance", "workload"):
                    assert macro in ("assert", "unreachable") or (
                        path == "systems/gateway/src/main.rs" and macro == "assert_eq"
                    ), (path, n)
                w.writerow([version, path, n, group, macro, s])
                tally[group] += 1
        results[version] = dict(measure(data), sites=dict(tally))
        print(version, tally, results[version]["total"], results[version]["systems"])
(out / "audit.json").write_text(json.dumps(results, indent=2) + "\n", newline="\n")
