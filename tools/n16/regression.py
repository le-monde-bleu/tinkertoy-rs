"""Gather fresh windows regression data in the disposable N15 checkout."""

import json, sys, hashlib, subprocess as sp, shutil, re, zipfile
from pathlib import Path as P

assert __debug__


def load(p):
    return json.loads(p.read_bytes())


def save(p, data):
    p.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


tree = P.cwd()
lab = P(sys.argv[1])
out = P(sys.argv[2]).resolve()
assert tree not in out.parents
revision = sp.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
assert revision == "552f2a67115de3059dda6f0def6032912c61b811"
results = P("results/open-assembly")
archive = results / "n15"
reg = archive / "regression"
work = P("target/n14")
jobs = "checker collect contracts driftarm driftia32 accept fullarm fullia32 level levelarm levelia32 matrixarm matrixia32 paths pin prior ready recheck relay relayarm relayia32 reviewarm reviewia32 runarm runia32 same stack windows".split()
files = [work / (job + ".exit") for job in jobs] + [
    P("target") / (job + ".exit")
    for job in ["install16", "cases16arm", "cases16ia32", "activity16", "timing16"]
]
exits = {p.stem: int(p.read_text()) for p in files}
assert not any(exits.values()), exits
save(reg / "jobs.json", dict(exits=exits, revision=revision))
for k in ("fixed", "replay", "collect"):
    log = work / ("collect.log" if k == "collect" else "accept.log")
    lines = log.read_text(errors="replace").splitlines()
    passed = [l for l in lines if l.startswith("PASS")]
    assert passed and not any("Traceback" in l for l in lines)
    save(reg / (k + ".json"), passed)
for phase in ("n14", "n14-full", "n14-replay"):
    for p in (reg / phase).rglob("*"):
        if p.is_file():
            shutil.copyfile(results / p.relative_to(reg), p)
for p in (tree / "target/n15-pins").glob("*.json"):
    shutil.copyfile(p, reg / "observed" / p.name)
shutil.copyfile("target/n6/candidate.tsv", reg / "candidate.tsv")
for v in ["direct", "held,queue,pool,stats"]:
    s = (lab / f"miri-{v}.log").read_text(errors="replace")
    assert s.count("test result: ok.") == 3 and "FAILED" not in s
    save(reg / f"miri-{v}.json", [l for l in s.splitlines() if l.startswith("test ")])
prior = load(out.parent / "n15/regression/downstream.json")
fresh = {}
for k, h in prior.items():
    data = (lab / "client" / k).read_bytes()
    fresh[k] = hashlib.sha256(data).hexdigest()
    if fresh[k] != h:
        assert (
            hashlib.sha256(
                data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            ).hexdigest()
            == h
        ), k
save(reg / "downstream.json", fresh)
sp.run([sys.executable, "-B", "tools/n15/verify.py", "--record"], check=True)
sp.run([sys.executable, "-B", "tools/n15/verify.py"], check=True)
# Keep test manifests and data, never ELF or Cargo outputs.
with zipfile.ZipFile(out / "regression.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(archive.rglob("*")):
        if p.is_file():
            assert p.suffix not in (".exe", ".elf", ".dll")
            z.write(p, p.relative_to(archive).as_posix())
    for name in [
        "units.csv",
        "invalidations.csv",
        "faults.csv",
        "decisions.csv",
        "regression.csv",
    ]:
        z.write(results / "n14-replay/regression/n6" / name, "matrix/" + name)
print("PASS", len(exits), "replay job receipts")
