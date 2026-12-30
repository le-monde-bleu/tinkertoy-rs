"""Rebuild P20 and the working recipes in the same absolute path."""

from pathlib import Path as P
import json, sys, subprocess as sp, tempfile, io, tarfile, shutil, re

sys.path.insert(0, "experiments/p19")
from common import r, inspect, arm

if not __debug__:
    raise RuntimeError("assertions required")
pin = "f1be14709116444ac8f24f76ce633310a8a3ddab"
root = P("experiments/p21")
out = root / "results"
out.mkdir(exist_ok=True)
pc = "i686-unknown-linux-gnu"
ref = r.read(P("experiments/p20/results/boards.json"))["apps"]


def run(*cmd, **env):
    return sp.check_output(
        cmd, cwd=w, env=dict(r.env, **env), text=True, encoding="utf8"
    )


def node(script, roles="monitor,actuator,gateway"):
    return json.loads(
        run(
            "node",
            "experiments/" + script + ".mjs",
            r.deps,
            P9_ONLY="arm,pc,p9," + roles,
        )
    )


def extract():
    paths = ".cargo Cargo.toml Cargo.lock apps systems modules foundation composition experiments/machine.mjs experiments/p1/baseline.json experiments/p9/check.mjs experiments/p15/check.mjs experiments/p19/work.mjs".split()
    data = sp.check_output(["git", "archive", pin, *paths])
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for item in t:
            if item.isfile():
                p = w / item.name
                assert w in p.resolve().parents
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(t.extractfile(item).read())
    (w / "out").mkdir()
    assert not (w / "target").exists()


def overlay():
    for pkg in ["irrigation", "sampler", "workloads"]:
        d = P("systems") / pkg
        shutil.copytree(
            d, w / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("target")
        )


def key(x):
    name = x["role"]
    return "word" if name == "gateway" and not x["pool"] else name


def baseline():
    records = []
    for target in [arm, pc]:
        for pkg, names, features in [
            ("irrigation", "gateway monitor actuator", "boot"),
            ("irrigation", "gateway", "boot,batch"),
            ("sampler", "sampler", "boot"),
            ("workloads", "pipeline thermal edge lifecycle", "boot"),
        ]:
            run(
                "cargo",
                "build",
                "--release",
                "--frozen",
                "-p",
                "tt-" + pkg,
                "--features",
                features,
                "--target",
                target,
                "--bins" if features == "boot" else "--bin=gateway",
            )
            for role in names.split():
                path = w / "target" / target / "release" / role
                x = dict(target=target, role=role, sha256=r.sha(path))
                inspect(path, x)
                old = next(y for y in ref if (y["target"], key(y)) == (target, key(x)))
                assert all(
                    x[k] == old[k] for k in ("file", "memory", "sections", "stacks")
                )
                if target == arm:
                    assert x["sha256"] == old["sha256"]
                records.append(x)
    r.write(out / "before.json", records)


def current():
    tests = run(
        "cargo",
        "test",
        "--frozen",
        "-p",
        "tt-irrigation",
        "-p",
        "tt-mixed",
        "-p",
        "tt-modules",
        "--test",
        "batch",
        "--test",
        "roles",
        "--test",
        "selection",
        "--test",
        "full",
        "--test",
        "execution",
        "--test",
        "scheduler",
    )
    (out / "host.txt").write_text(tests.strip() + "\n", encoding="utf8", newline="\n")
    records = []

    def verify(rows):
        for x in rows:
            path = w / "target" / x["target"] / "release" / x["role"]
            inspect(path, x)
            old = next(y for y in ref if (y["target"], key(y)) == (x["target"], key(x)))
            for k in ["output", "tx", "normalized", "stacks"]:
                if k in old:
                    assert x[k] == old[k], (key(x), k)
            assert list(old["pool"].values()) == list(x["pool"].values())
            records.append(x)
        r.write(out / "after.json", records)

    verify(node("p19/work"))
    verify([dict(x, role="sampler") for x in node("p15/check")])
    verify(node("p9/check")["results"])
    p = w / "experiments/p9/check.mjs"
    orig = p.read_text()
    p.write_text(orig.replace('"--features","boot"', '"--features","boot,batch"'))
    verify(node("p9/check", "gateway")["results"])
    p.write_text(orig)
    assert len(records) == 18


def swaps():
    # Each binary has one changed binding; only the composition roots are edited.
    irr = w / "systems/irrigation/src"
    work = w / "systems/workloads/src"

    def replace(p, a, b):
        s = p.read_text()
        assert s.count(a) == 1, (p, a)
        p.write_text(s.replace(a, b), newline="\n")

    for d, names in [
        (irr, ["registry", "array", "schedule"]),
        (work, ["registry", "array", "jobs"]),
    ]:
        for name in names:
            shutil.copyfile(root / (name + ".rs"), d / (name + ".rs"))
    for f in (irr / "monitor.rs", irr / "actuator.rs", work / "thermal.rs"):
        old = "use tt_modules::execution::"
        if f.parent == irr:
            replace(
                f,
                old + "{Events, Registry as Handlers};",
                old + "Events; mod registry;use registry::Sparse as Handlers;",
            )
        else:
            replace(
                f,
                old + "Registry as Handlers;",
                "mod registry;use registry::Sparse as Handlers;",
            )
        replace(f, "new(Handlers([", "new(Handlers::new([")
    replace(
        work / "pipeline.rs",
        "type Jobs = transfer::Fifo;",
        "mod jobs;type Jobs=jobs::Ring;",
    )
    replace(
        work / "lifecycle.rs",
        "type ReadyQueue = Fifo<2>;",
        "mod array;type ReadyQueue=array::Array<2>;",
    )
    replace(
        work / "edge.rs",
        "type Mode = Auto;",
        "type Mode = tt_modules::services::full::All;",
    )
    replace(
        w / "systems/sampler/src/main.rs",
        "type Port = Direct;",
        "type Port = tt_modules::services::full::Split;",
    )
    records = []

    def collect(rows, change):
        for x in rows:
            path = w / "target" / x["target"] / "release" / x["role"]
            inspect(path, x)
            old = next(y for y in ref if (y["target"], key(y)) == (x["target"], key(x)))
            for k in ("tx", "normalized", "output", "stacks"):
                if k in old:
                    assert x[k] == old[k]
            if x["role"] in ("edge", "sampler"):
                assert list(x["pool"].values()) == [20]
            x["change"] = dict(
                pipeline="ring", lifecycle="array", thermal="sparse", edge="full"
            ).get(x["role"], change)
            records.append(x)
        r.write(out / "swaps.json", records)

    collect(node("p19/work"), "work")
    collect([dict(x, role="sampler") for x in node("p15/check")], "split")
    collect(node("p9/check", "monitor,actuator")["results"], "sparse")
    js = w / "experiments/p9/check.mjs"
    replace(js, '"--features","boot"', '"--features","boot,batch"')
    p = irr / "threads.rs"
    original = p.read_text()
    alt = '#[path="array.rs"] mod array;use array::Array;\n'
    for change in ("ReadyQueue", "WaitQueue", "Scheduler"):
        if change == "Scheduler":
            src = (
                original[: original.index("use tt_modules")]
                + alt
                + '#[path="schedule.rs"] mod schedule; use tt_modules::scheduler::assembly::Fifo;type WaitQueue=Fifo<SLOTS>;type Scheduler=schedule::Run;\n'
                + original[original.index("pub type ReaderSet") :]
            )
            src = (
                src[: src.index("let core =")]
                + "Self::new(Scheduler::default(),WaitQueue::default())\n}}\n"
            )
        else:
            src = original.replace(
                "type " + change + " = Fifo", alt + "type " + change + " = Array"
            )
        assert src != original
        p.write_text(src, newline="\n")
        run("cargo", "test", "--frozen", "-p", "tt-irrigation", "--tests")
        collect(node("p9/check", "gateway")["results"], change)
    assert len(records) == 20


def reject():
    p = w / "systems/irrigation/src/threads.rs"
    original = p.read_text()
    for name, src, expected in [
        (
            "capacity",
            original.replace(
                "type WaitQueue = Fifo<SLOTS>;", "type WaitQueue = Fifo<2>;"
            ),
            "Fits",
        ),
        ("wake", original.replace(", Wake => Keep", ""), "Wake"),
    ]:
        p.write_text(src)
        proc = sp.run(
            ["cargo", "check", "--frozen", "-p", "tt-irrigation", "--lib"],
            cwd=w,
            env=r.env,
            capture_output=True,
        )
        assert (
            proc.returncode
            and b"E0599" in proc.stderr
            and expected.encode() in proc.stderr
        ), (name, proc.stderr)
        (out / (name + ".txt")).write_text(
            "\n".join(
                l
                for l in proc.stderr.decode().splitlines()
                if l.startswith("error[") or expected in l
            )
            + "\n",
            encoding="utf8",
            newline="\n",
        )

    p.write_text(original, newline="\n")


def probes():
    # Optional size-only ablation. Run separately from functional acceptance.
    p = w / "systems/irrigation/src/lib.rs"
    q = p.with_name("threads.rs")
    s = p.read_text()
    a = s.index("            // An invalid")
    b = s.index("\n        }\n    }", a)
    orig = """            assert!((1..SLOTS).contains(&id) && self.run.state(id) == Some(State::Blocked));
            let Some(b) = read() else { break };
            let n = &mut self.filled[id - 1];
            self.data[id - 1].write(usize::from(*n), b);
            *n += 1;
            if *n == 32 {
                self.data[id - 1].publish();
                self.wait.remove(0, id);
                self.run.send(Wake(id)).unwrap();
            }"""

    checked = s[:a] + orig + s[b:]
    reject = checked.replace(
        "assert!((1..SLOTS).contains(&id) && self.run.state(id) == Some(State::Blocked));",
        "if !(1..SLOTS).contains(&id) || self.run.state(id)!=Some(State::Blocked){return}",
    )
    keep = q.read_text()
    std = keep.replace("=> Keep", "=> Standard")
    bare = std.replace(
        "type Scheduler = Assembler<Core, Routes>;", "type Scheduler = Core;"
    ).replace("Scheduler::new(core)", "core")

    def group(name, configs):
        rows = []
        for label, lib, policy in configs:
            p.write_text(lib, newline="\n")
            q.write_text(policy, newline="\n")
            for target in (arm, pc):
                run(
                    "cargo",
                    "build",
                    "--release",
                    "--frozen",
                    "-p",
                    "tt-irrigation",
                    "--bin",
                    "gateway",
                    "--features",
                    "boot,batch",
                    "--target",
                    target,
                )
                path = w / "target" / target / "release/gateway"
                row = dict(target=target, role=label, sha256=r.sha(path))
                inspect(path, row)
                rows.append(row)
        r.write(out / (name + ".json"), rows)

    group(
        "probe",
        [
            ("explicit", checked, keep),
            ("standard", checked, std),
            ("direct", checked, bare),
        ],
    )
    group(
        "guard",
        [("assert", checked, keep), ("reject", reject, keep), ("burst", s, keep)],
    )

    def hint(code, names):
        for name in names:
            code = code.replace("    " + name + "(", "    #[inline]\n    " + name + "(")
        return code

    group(
        "placement",
        [
            (label, hint(s, attrs), hint(keep, attrs))
            for label, attrs in [
                ("normal", []),
                ("constructor", ["fn default", "pub fn new"]),
                (
                    "boundary",
                    ["fn default", "pub fn new", "pub fn drain", "fn enqueue"],
                ),
            ]
        ],
    )


def stack():
    row = next(
        x
        for x in r.read(out / "after.json")
        if key(x) == "gateway" and x["target"] == arm
    )
    run(
        "cargo",
        "build",
        "--release",
        "--frozen",
        "-p",
        "tt-irrigation",
        "--bin",
        "gateway",
        "--features",
        "boot,batch",
        "--target",
        arm,
    )
    r.write(w / "out/p9.json", dict(results=[row]))
    sp.run([sys.executable, "-B", "experiments/p10/trace.py", w], env=r.env, check=True)
    for ext in ("gz", "json"):
        shutil.copyfile(w / ("out/p9-gateway." + ext), out / ("gateway-sp." + ext))


def miri():
    data = run(
        "cargo",
        "+nightly-2025-02-01",
        "miri",
        "test",
        "--frozen",
        "-p",
        "tt-irrigation",
        "--test",
        "roles",
        "--test",
        "batch",
        "--",
        "--test-threads=1",
    )
    assert len(re.findall(r"\.\.\. ok", data)) == 9
    (out / "miri.txt").write_text(data.strip() + "\n", encoding="utf8", newline="\n")


def main():
    with tempfile.TemporaryDirectory(prefix="tt-p21-re-", dir=P.home()) as t:
        global w
        w = P(t) / "clean"
        extract()
        jobs = sys.argv[1:] or [
            "baseline",
            "current",
            "stack",
            "miri",
            "reject",
            "swaps",
        ]
        if "baseline" in jobs:
            baseline()
            target = w / "target"
            assert target.resolve() == P(t).resolve() / "clean" / "target"
            target.rename(P(t) / "p20-target")
        assert not (w / "target").exists()
        overlay()
        for job in jobs:
            if job != "baseline":
                globals()[job]()
    if not sys.argv[1:]:
        sp.run([sys.executable, "-B", root / "audit.py"], check=True)


if __name__ == "__main__":
    main()
