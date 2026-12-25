"""Collect completed legacy and compatibility jobs from two disposable clones."""

from pathlib import Path as P
import sys, subprocess as sp, json, shutil

assert __debug__
a, c = map(P, sys.argv[1:])
out = P("results/open-assembly/n10")
exits = {}
for name, root in [("legacy", a), ("compat", c)]:
    statuses = {p.stem: int(p.read_text()) for p in (root / "target").glob("*.exit")}
    assert statuses and not any(statuses.values()), statuses
    exits[name] = statuses
for alias, name in zip(
    "arm0 base0 host0 plat0 attribution delivery miri0 miri1 miri2".split(),
    "arm base host plat attr last miriAll migration newMiri".split(),
    strict=True,
):
    shutil.copyfile(a / "target" / (name + ".exit"), a / "target" / (alias + ".exit"))


def execute(*args):
    sp.run([sys.executable, "-B", *args], cwd=c, check=True)


for f in [
    "host/contract-check/evidence.tsv",
    "systems/common/build.rs",
    "systems/role-build.rs",
    "platforms/arm/board/machine.rs",
    "platforms/ia32/machine.rs",
    "platforms/ia32/pc.rs",
]:
    assert P(f).read_text() == (c / f).read_text(), f
execute(P("tools/n8/detached.py").resolve(), a.resolve())
execute("tools/n7/verify.py", "--collect", (c / "target/n7/dir").read_text().strip())
execute("tools/n7/verify.py")
for group in ["n6", "n7"]:
    shutil.copytree(c / "results/native" / group, out / group, dirs_exist_ok=True)
for p in (c / "results/open-assembly/n9").glob("*.json"):
    if p.name in ("cases.json", "boots.json"):
        shutil.copyfile(p, out / ("n9-" + p.name))
(out / "exits.json").write_text(json.dumps(exits, indent=2, sort_keys=True) + "\n")
lines = (c / "target/stale.log").read_text().splitlines()
i = next(i for i, s in enumerate(lines) if "stale source or toolchain" in s)
(out / "stale.txt").write_text("\n".join(lines[i : i + 3]) + "\n")
n4 = {}
for k in json.loads((out / "n6/prior.json").read_bytes()):
    if k.startswith("N4/native/"):
        x = json.loads(
            (c / "target/n4" / (k[len("N4/native/") :] + ".json")).read_bytes()
        )
        n4[k[3:]] = {s: x[s] for s in ["sha256", "sizes", "trace"]}
(out / "n4.json").write_text(json.dumps(n4, sort_keys=True, indent=2) + "\n")
