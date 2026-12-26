"""Collect only fresh outputs from the isolated regression tree; never cache ELF files."""

import json, sys, hashlib, zipfile, subprocess as sp
from pathlib import Path as P

assert __debug__
root = P("results/open-assembly")
out = root / "n18"
copy = P(sys.argv[1]).resolve()
lab = P(sys.argv[2])
assert copy != P.cwd() and sp.check_output(
    ["git", "rev-parse", "HEAD"], cwd=copy, text=True
).strip().startswith("d741ac4")
start = (copy.parent / "tinkertoy-rs-18test/target/pins36.json").stat().st_mtime


def fresh(p):
    assert p.stat().st_mtime >= start, p
    return p.read_bytes()


def load(p):
    return json.loads(p.read_bytes())


def save(name, v):
    (out / name).write_text(
        json.dumps(v, indent=2, sort_keys=True) + "\n", newline="\n"
    )


candidate = fresh(copy / "target/n6/candidate.tsv")
for row in candidate.decode().splitlines()[1:]:
    target, key, digest, record = row.split()
    arch = "arm" if target.startswith("thumb") else "ia32"
    name = {
        "lazy-free_list": "default",
        "linked-free_list": "linked",
        "lazy-buddy": "buddy",
        "lazy-free_list-kill": "kill",
    }[key]
    binary = copy / "target/n6" / arch / f"observe-{name}-full.elf"
    assert hashlib.sha256(fresh(binary)).hexdigest() == digest
    assert (
        hashlib.sha256(
            fresh(copy / root / "n14/legacy" / f"{arch}-{key}.json")
        ).hexdigest()
        == record
    )
(out / "review/candidate.tsv").write_bytes(candidate)

jobs = {}
for parent, keys in [
    (
        copy / "target/n14",
        "collect paths prior relay relayarm relayia32 level levelarm levelia32 windows contracts fullarm fullia32 reviewarm reviewia32 runarm runia32 driftarm driftia32 checker pin same recheck ready matrixarm matrixia32 stack",
    ),
    (copy / "target", "install18 cases18arm cases18ia32 activity18"),
    (P("target"), "n18arm n18ia32 outer18 miri18 capacity18 irq18 limits18"),
]:
    for key in keys.split():
        assert int(fresh(parent / (key + ".exit"))) == 0, key
        log = fresh(parent / (key + ".log")).decode(errors="replace").splitlines()
        jobs[key] = dict(
            exit=0,
            lines=len(log),
            passed=[
                s
                for s in log
                if s.startswith(("PASS ", "test ", "clean ", "changed ", "added "))
            ],
        )
save("jobs.json", jobs)


def passed(p):
    lines = fresh(p).decode(errors="replace").splitlines()
    return [
        x.split()[1] for x in lines if x.startswith("test ") and x.endswith(" ... ok")
    ]


tests = {}
for group in ["host", "miri"]:
    for case in [
        "single",
        "pair",
        "triple",
        "four",
        "default",
        "eight",
        "reverse",
        "uniform",
    ]:
        tests[group + "/" + case] = passed(P(f"target/n17-{group}-{case}.log"))
for case in ["direct", "held,queue,pool,stats"]:
    tests["legacy/" + case] = passed(lab / f"miri-{case}.log")
extra = passed(P("target/capacity18.log"))
assert len(extra) == 8 and sorted(extra[:4]) == sorted(extra[4:])
tests["host/capacity"] = extra[:4]
tests["miri/capacity"] = extra[4:]
for p in (
    "components/dispatch/src/lib.rs",
    "components/dispatch/entry.rs",
    "assembly/port.rs",
    "host/contract-check/open.tsv",
):
    assert (copy / p).read_bytes().replace(b"\r\n", b"\n") == P(p).read_bytes().replace(
        b"\r\n", b"\n"
    )
save("tests.json", tests)
R = copy / root
with zipfile.ZipFile(out / "regression.zip", "w", zipfile.ZIP_DEFLATED) as z:

    def add(p):
        assert p.suffix in (".json", ".gz", ".csv", ".tsv", ".txt")
        z.writestr(p.relative_to(R).as_posix(), fresh(p))

    for g in ["n14-replay", "n14-full", "n14"]:
        for p in sorted((R / g).glob("*")):
            if p.is_file() and (
                p.suffix == ".gz"
                or (
                    p.suffix == ".json"
                    and (
                        p.name.startswith(("arm-", "ia32-", "geometry-"))
                        or p.stem
                        in (
                            "tests",
                            "level-tests",
                            "stack",
                            "paths",
                            "same-path",
                            "exhaustion",
                        )
                    )
                )
            ):
                if (
                    p.stem in ("arm-sections", "ia32-sections")
                    or g == "n14"
                    and p.stem == "tests"
                ):
                    continue
                if p.stat().st_mtime >= start:
                    add(p)
    for p in (R / "n14-replay/n10").glob("*.json"):
        add(p)
    for p in (R / "n14-replay/regression").glob("*.json"):
        add(p)
    for g in ["n6", "n7"]:
        for p in (R / "n14-replay/regression" / g).glob("*"):
            if p.suffix == ".csv" and p.stat().st_mtime >= start:
                add(p)
    for p in (R / "n14/legacy").glob("*"):
        if (
            p.is_file()
            and p.suffix in (".json", ".csv", ".tsv")
            and p.stat().st_mtime >= start
        ):
            add(p)
    for a in ["arm", "ia32"]:
        for name in [a, "external-" + a, "renamed-" + a]:
            for p in sorted((R / "n15" / name).glob("*")):
                add(p)
    for p in sorted((R / "n15/activity").glob("*")):
        add(p)
print("collected", len(jobs), "jobs")
