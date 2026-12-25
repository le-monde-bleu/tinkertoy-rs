"""Independent checks for the replay chain and developer cost measures."""

import json, re, gzip, hashlib
from pathlib import Path as P


def read(p):
    return json.loads(p.read_bytes())


def live(path):
    return [
        l.strip()
        for l in path.read_text().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


def cost(paths):
    lines = [l for p in paths for l in live(p)]
    return dict(
        files=len(paths),
        lines=len(lines),
        cfg=sum(l.startswith("#[cfg(") for l in lines),
        unsafe=sum(bool(re.search(r"\bunsafe\b", l)) for l in lines),
        traits=sum("pub trait " in l for l in lines),
        macros=sum("macro_rules!" in l for l in lines),
    )


def audit(root, save, sha, obs, summary):
    r = root / "regression"
    jobs = read(r / "jobs.json")
    assert not any(jobs["exits"].values())
    exits = read(r / "n14-replay/regression/exits.json")
    assert len(exits) == 38 and not any(exits.values())
    for phase in ("n14", "n14-full", "n14-replay"):
        base = r / phase
        m = read(base / "manifest.json")
        for f in base.rglob("*"):
            if f.is_file() and f.name != "manifest.json":
                assert sha(f) == m.get("files", m)[f.relative_to(base).as_posix()], f
    for key, digest in read(r / "n14/manifest.json")["linked"].items():
        assert sha(r / key / "manifest.json") == digest
    for variant in ("direct", "held,queue,pool,stats"):
        tests = read(r / f"miri-{variant}.json")
        assert sorted(l.split()[1] for l in tests if l.endswith("... ok")) == [
            "check_lanes",
            "check_receipt",
            "exercise",
            "parent",
        ]
    candidates = (r / "candidate.tsv").read_text().splitlines()
    pins = P("host/contract-check/evidence.tsv").read_text().splitlines()
    assert len(pins) == 9 and candidates[0] == pins[0]
    for x, y in zip(pins[1:], candidates[1:], strict=True):
        t, k, elf, h = x.split()
        t2, k2, e2, h2 = y.split()
        assert (t, k) == (t2, k2)
        file = ("arm-" if t.startswith("thumb") else "ia32-") + k + ".json"
        rebuilt = r / "observed" / file
        approved = root.parent / "n14/legacy" / file
        assert sha(rebuilt) == h2 and read(rebuilt)["sha256"] == e2
        assert (
            hashlib.sha256(approved.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            == h
        )
        assert dict(read(rebuilt), sha256=elf) == read(approved)
    for a in ("arm", "ia32"):
        for name in ("edge", "held"):
            pairs = read(root / f"pairs-{a}-{name}.json")
            assert pairs["stats_ns"] == summary(pairs["pairs_ns"])
            if name == "held":
                assert pairs["sha256"] == [
                    read(root / f"external-{a}" / (key + ".json"))["sha256"]
                    for key in ("held", "held-queue-pool")
                ]
            else:
                assert (
                    pairs["sha256"][0] == read(root / a / "control-edge.json")["sha256"]
                )
        rename = root / ("renamed-" + a)
        b = root / ("external-" + a)
        assert read(rename / "package.json") == read(b / "package.json")
        assert (
            read(rename / "alternate.json")["frames"]
            == read(b / "held-queue-pool.json")["frames"]
        )
    comparison = {}
    for key, value in read(root / "defaults.json").items():
        if not key.startswith("arm/"):
            continue
        role = key.split("/")[1]
        comparison[role] = []
        for id in ("control-" + role, role + "-" + value["case"]):
            d = read(root / "activity" / (id + ".json"))
            x = read(root / "arm" / (id + ".json"))
            assert d["meta"]["sha256"] == x["sha256"] and d["meta"]["role"] == role
            raw = gzip.decompress((root / "activity" / (id + ".gz")).read_bytes())
            assert obs.ar.replay(d["meta"], raw) == d["active"]
            comparison[role].append(
                dict(
                    joint=d["active"]["joint"],
                    reserved=d["meta"]["stacks"],
                    sections=x["sections"],
                )
            )
    save("activity.json", comparison)
    examples = P("examples/n15")
    c = read(r / "downstream.json")
    for p in (examples / "downstream").rglob("*"):
        if p.is_file():
            assert c[p.relative_to(examples / "downstream").as_posix()] == sha(p)
    assert c["Cargo.lock"] == sha(r / "client.lock")
    before = read(root.parent / "n14/budget.json")
    link = cost([examples / "link.rs"])
    bound = before["totals"]["lines"] + link["lines"] + before["generated"]
    assert bound <= 10423

    def auxiliary(paths):
        # Count the tooling separately. Rust syntax counts do not apply.
        return dict(files=len(paths), lines=sum(len(live(p)) for p in paths))

    stats = dict(
        framework=before["totals"],
        framework_edges=before["framework_edges"],
        compatibility_linker=link,
        bound_including_linker_and_generated=bound,
        old_example_build=cost(
            [P("systems/common/build.rs"), P("systems/role-build.rs")]
        ),
        new_example_build=cost(
            list(examples.glob("*/build.rs")) + [examples / "link.rs"]
        ),
        consumer=cost(list((examples / "downstream").rglob("*.rs"))),
        toml=auxiliary(list(examples.rglob("*.toml"))),
        export=auxiliary(list(P("tools/n15").glob("*.ps1"))),
        test=auxiliary(list(P("tools/n15").glob("*.py"))),
    )
    assert not any(stats[k]["unsafe"] for k in ("new_example_build", "consumer"))
    save("cost.json", stats)
    print(
        "PASS replay chain, Miri, frozen evidence, activation traces, timing and costs"
    )
