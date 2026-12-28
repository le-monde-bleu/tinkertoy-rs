"""Isolated copies only. Compile once per change, time each selection separately."""

from pathlib import Path as P
import json, sys, shutil, subprocess as sp, time, os, re, difflib, hashlib

assert __debug__
src = P("tools/n28")
tmp = P("target/swaps28").resolve()
out = P("results/open-assembly/n28")
lab = tmp / "tools/n28/lab"
app = "tools/n28/lab/src/lib.rs"
gate = "components/control/src/lib.rs"
transfer = "src/contracts/transfer.rs"
model = "tools/n28/lab/src/model/mod.rs"
d = "tools/n28/lab/src/model/d.rs"


def copy():
    for f in (
        "src",
        "components/control",
        "components/fixed",
        "components/scan",
        "components/table",
        "components/fifo",
        "components/pool",
        "apps/pipeline",
        "tools/n28/lab",
    ):
        shutil.copytree(
            f,
            tmp / f,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target", ".git"),
        )
    shutil.copy("Cargo.toml", tmp)
    old = P("tools/resource-lab/src")
    shutil.copytree(old / "model", tmp / d.rsplit("/", 1)[0], dirs_exist_ok=True)
    shutil.copy(old / "model.rs", tmp / model)


def execute(args):
    start = time.perf_counter_ns()
    proc = sp.run(
        args,
        cwd=lab,
        capture_output=True,
        text=True,
        errors="replace",
        env=dict(os.environ, CARGO_TARGET_DIR=str(tmp / "build")),
    )
    return proc, (time.perf_counter_ns() - start) // 1000


def build():
    p, t = execute(
        ["cargo", "test", "--frozen", "--lib", "--no-run", "--message-format=json"]
    )
    assert p.returncode == 0, p.stderr[-2000:]
    return (
        next(
            json.loads(l)["executable"]
            for l in p.stdout.splitlines()
            if json.loads(l).get("executable")
        ),
        t,
    )


# Fixed before collecting outcomes. Test functions can share prerequisites.
deps = {
    "fifo_order": "queue",
    "reuse": "pool",
    "inbox": "fifo_order reuse",
    "stage": "controller method transfer",
    "pipeline": "inbox stage",
    "protocol": "wire",
    "joined": "pipeline protocol",
    "conflict": "d",
    "retire": "d",
    "early": "machine",
    "foreign": "transfer",
    "pressure": "transfer",
    "duplicate": "session",
    "rollback": "session",
    "strong::common": "session transfer",
    "strong::reconnect": "epoch",
}
group = "fifo_order inbox pipeline joined"
pool = "reuse inbox pipeline joined"
both = "fifo_order reuse inbox pipeline joined"
stream = "stage pipeline joined"
sessions = "duplicate rollback strong::common"
channel = "stage pipeline joined foreign pressure strong::common"
replacements = {
    "queue": [
        ("fifo::Circular<u8, 2>", "tinkertoy_rs::request::Shift<u8>"),
        ("fifo::Circular<Job, 2>", "tinkertoy_rs::request::Shift<Job>"),
    ],
    "pool": [("pool::Bitmap<2>", "tinkertoy_rs::modules::Slots")],
    "controller": [
        ("fixed::Fixed<scan::Scan>", "tinkertoy_rs::modules::Dynamic<scan::Scan>")
    ],
    "wire": [
        ("type Wire = Tagged;", "type Wire = tinkertoy_rs::transfer::OneShot;"),
        (
            "type Peer = CleanSession;",
            "type Peer = tinkertoy_rs::interaction::SingleTerminal;",
        ),
        ("const REPLY: u16 = 1;", "const REPLY: u16 = 0;"),
    ],
    "method": [("modules::ChannelStage", "modules::InlineStage")],
}
# File edits and shortest distinguishing transcripts. Only laboratory copies.
faults = {
    "alias": (
        d,
        "r.put(i, ready",
        "r.put(0, ready",
        "d",
        "conflict retire",
        "29 09 09",
        "conflict",
    ),
    "pending": (
        d,
        "(r.get(i) == 0).then_some",
        "true.then_some",
        "d",
        "conflict retire",
        "21 01 31",
        "retire",
    ),
    "reuse": (
        model,
        "(8, 3) if v == 48 + g",
        "(8, 1 | 3) if v & 7 == g",
        "machine",
        "early",
        "51 81",
        "early",
    ),
    "domain": (
        transfer,
        "self.active.as_ref().map(|p| p.id) != Some(loan.0)",
        "self.active.is_none()",
        "transfer",
        channel,
        "submit A; submit B; stop A; return A to B",
        "foreign",
    ),
    "duplicate": (
        gate,
        "let staged = stage(value)?;\n        slot.id = 0;",
        "let staged = stage(value)?;",
        "session",
        sessions,
        "1 2 3 4 5 accept accept",
        "duplicate",
    ),
    "pressure": (
        transfer,
        "return Notice::Backpressure;",
        "return Notice::Queued;",
        "transfer",
        channel,
        "submit; notify; notify; notify",
        "pressure",
    ),
    "rollback": (
        gate,
        "let staged = stage(value)?;\n        slot.id = 0;",
        "slot.id = 0;\n        let staged = stage(value)?;",
        "session",
        sessions,
        "1 2 3 4 5 refuse accept",
        "rollback",
    ),
}
manual = {
    "queue": group,
    "pool": pool,
    "controller": stream,
    "wire": "protocol joined",
    "method": stream,
    "queue pool": both,
}


def select(changes, graph):
    def roots(u, stack):
        if u in stack:
            raise ValueError
        if u in known:
            return {u}
        if not graph[u]:
            raise ValueError
        return set().union(*(roots(t, stack + [u]) for t in graph[u].split()))

    try:
        if set(graph) != set(deps) or not changes or not changes <= known:
            return sorted(deps)
        return sorted(k for k in deps if changes & roots(k, []))
    except (ValueError, KeyError):
        return sorted(deps)


known = set(replacements) | {"session", "d", "machine", "transfer", "epoch"}


def cases():
    yield "baseline", app, [], set(), sorted(deps), "", ""
    for name, tests in manual.items():
        yield name, app, [e for c in name.split() for e in replacements[c]], set(
            name.split()
        ), sorted(tests.split()), "", ""
    for name, (file, a, b, root, tests, path, detector) in faults.items():
        yield "fault-" + name, file, [(a, b)], {root}, sorted(
            tests.split()
        ), path, detector


def record(name, obj):
    (out / name).write_text(
        json.dumps(obj, indent=2, sort_keys=True) + "\n", newline="\n"
    )


def campaign():
    copy()
    # All fresh binaries are validated against the original, including every negative control.
    rows = {}
    for name, file, edits, changes, hand, path, detector in cases():
        f = tmp / file
        before = f.read_bytes()
        old = before.decode().replace("\r\n", "\n")
        s = old
        for a, b in edits:
            assert s.count(a) == 1, (name, a)
            s = s.replace(a, b)
        local = select(changes, deps)
        assert local == hand, (name, local, hand)
        diff = list(
            difflib.unified_diff(old.splitlines(), s.splitlines(), n=0, lineterm="")
        )
        row = dict(
            file=file if edits else None,
            diff=diff,
            added=sum(x.startswith("+") for x in diff[2:]),
            removed=sum(x.startswith("-") for x in diff[2:]),
            roots=sorted(changes),
            local=local,
            manual=hand,
            witness=path,
        )
        try:
            if edits:
                f.write_text(s, newline="\n")
            exe, row["compile_us"] = build()
            for kind, tests in [
                ("full", sorted(deps)),
                ("hand", hand),
                ("selected", local),
            ]:
                p, elapsed = execute([exe, "--exact", *tests, "--test-threads=1"])
                statuses = dict(
                    re.findall(r"^test ([\w:]+) \.\.\. (ok|FAILED)$", p.stdout, re.M)
                )
                assert sorted(statuses) == tests, (name, p.stdout[-900:], p.stderr)
                failed = sorted(k for k, v in statuses.items() if v == "FAILED")
                assert (p.returncode == 101 if detector else p.returncode == 0) and (
                    not detector or detector in failed
                ), (name, p.stdout[-1500:])
                row[kind] = {"us": elapsed, "fail": failed, "cases": statuses}
                if kind == "full" and failed:
                    row["diagnostic"] = p.stdout[p.stdout.index("failures:") :][-1600:]
            assert row["full"]["fail"] == row["hand"]["fail"] == row["selected"]["fail"]
            if not detector:
                p, t = execute(
                    [
                        "cargo",
                        "+nightly-2025-02-01",
                        "miri",
                        "test",
                        "--frozen",
                        "--lib",
                        "--",
                        "--test-threads=1",
                    ]
                )
                assert p.returncode == 0 and "16 passed" in p.stdout, (
                    name,
                    p.stdout[-900:],
                    p.stderr[-1100:],
                )
                row["miri"] = sorted(
                    re.findall(r"^test ([\w:]+) \.\.\. ok$", p.stdout, re.M)
                )
                assert row["miri"] == sorted(deps)
                row["miri_us"] = t
            print(name, local, row["full"]["fail"], flush=True)
            rows[name] = row
            record("swaps.json", dict(dependencies=deps, rows=rows))
        finally:
            if edits:
                f.write_bytes(before)


if __name__ == "__main__":
    campaign()
