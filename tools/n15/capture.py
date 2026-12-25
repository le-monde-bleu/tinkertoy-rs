"""Collect pre-verified replay receipts, independent build inputs and Miri output."""

from pathlib import Path as P
import hashlib, json, re, shutil, sys, subprocess

assert __debug__
tree, lab = map(P, sys.argv[1:])
d = P("results/open-assembly/n15/regression")
d.mkdir(exist_ok=True)


def copy(source, name):
    (d / name).parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(source, d / name)


def save(name, obj):
    (d / name).write_text(
        json.dumps(obj, sort_keys=True, indent=2) + "\n", newline="\n"
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


revision = subprocess.check_output(
    ["git", "-C", tree, "rev-parse", "HEAD"], text=True
).strip()
assert revision.startswith("92c0b3b")
work = tree / "target/n14"
jobs = "checker collect contracts driftarm driftia32 fixed fullarm fullia32 level levelarm levelia32 matrixarm matrixia32 paths pin prior ready recheck relay relayarm relayia32 replay reviewarm reviewia32 runarm runia32 same stack windows".split()
exits = {k: int((work / (k + ".exit")).read_text()) for k in jobs}
assert not any(exits.values())
save("jobs.json", dict(revision=revision, exits=exits))
for key in ("collect", "fixed", "replay"):
    lines = (work / (key + ".log")).read_text(errors="replace").splitlines()
    passes = [l for l in lines if l.startswith("PASS")]
    assert passes and not any("Traceback" in l for l in lines)
    save(key + ".json", passes)
for phase in ["n14-replay", "n14-full", "n14"]:
    base = tree / "results/open-assembly" / phase
    files = ["manifest.json", "tests.json", "sizes.csv"]
    if phase == "n14-replay":
        files += [
            "level-tests.json",
            "regression/exits.json",
            "regression/revisions.json",
            "regression/n6/sha256.json",
        ]
    if phase == "n14":
        files += ["legacy-deltas.csv", "arm-drift.json", "ia32-drift.json"]
    for file in files:
        copy(base / file, phase + "/" + file)
for p in (tree / "target/n15-pins").glob("*.json"):
    copy(p, "observed/" + p.name)
copy(tree / "target/n6/candidate.tsv", "candidate.tsv")
for variant in ["direct", "held,queue,pool,stats"]:
    text = (lab / f"miri-{variant}.log").read_text(errors="replace")
    assert text.count("test result: ok.") == 3 and "FAILED" not in text
    save(
        "miri-" + variant + ".json",
        [s for s in text.splitlines() if s.startswith("test ")],
    )
inputs = {}
for p in (lab / "client").rglob("*"):
    k = p.relative_to(lab / "client").as_posix()
    if p.is_file() and k.split("/")[0] not in ("target", "cargo-home"):
        inputs[k] = sha(p)
save("downstream.json", inputs)
copy(lab / "client/Cargo.lock", "client.lock")
print("Archived", len(jobs), "jobs and", len(inputs), "client inputs")
