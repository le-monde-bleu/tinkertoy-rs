"""Additional P23 probes; all source mutations are in the disposable checkout."""

import re, shutil, subprocess as sp, sys
from pathlib import Path as P


def tests(w, run, out, r):
    host = run(
        "cargo",
        "test",
        "--frozen",
        "--workspace",
        "--features",
        "tt-composition/machine",
        "--lib",
        "--tests",
    )
    names = re.findall(r"^test (.+) \.\.\. ok$", host, re.M)
    assert len(names) >= 75 and any("two_readers_three" in x for x in names)
    r.write(out / "host.json", sorted(names))
    logs = []
    for pkg, opts in [
        ("tt-composition", ["--features", "machine", "--test", "receiving"]),
        ("tt-gateway", ["--test", "batch", "--test", "view", "--test", "roles"]),
    ]:
        logs.append(
            run(
                "cargo",
                "+nightly-2025-02-01",
                "miri",
                "test",
                "--frozen",
                "-p",
                pkg,
                *opts
            )
        )
    (out / "miri.txt").write_text(
        "\n".join(x.strip() for x in logs) + "\n", newline="\n"
    )


def boundary(w, out, r):
    (w / "out").mkdir()
    # Use the archived scanner with a three-project selection and one extra delivery mode.
    src = P("experiments/p22-eval/boundary.py").read_text()
    for a, b in [
        (
            'roles = "monitor actuator gateway pipeline lifecycle thermal edge sampler"',
            'roles = "monitor actuator gateway"',
        ),
        ('["boot", "boot,batch"]', '["boot","boot,batch","boot,batch-copy"]'),
        (
            "else n)\n                    if binary",
            'else "copy" if mode.endswith("-copy") else n)\n                    if binary',
        ),
        ("assert len(images) == 9", "assert len(images)==5"),
    ]:
        assert src.count(a) == 1
        src = src.replace(a, b)
    sp.run([sys.executable, "-B", "-", w], check=True, input=src.encode(), env=r.env)
    data = r.read(w / "out/boundary.json")
    old = r.read(P("experiments/p22-eval/results/boundary.json"))
    for arch, v in data.items():
        assert v["expanded"]["tt-startup"] == old[arch]["expanded"]["tt-startup"]
        for name, img in v["images"].items():
            files = img["files"]
            assert ("modules/src/services/pool.rs" in files) == (
                name in ("gateway", "copy")
            )
            assert ("modules/src/services/requests.rs" in files) == (
                name not in ("monitor", "actuator")
            )
    r.write(out / "boundary.json", data)


def swaps(w, run, out, r, board, compare):
    ref = r.read(out / "after.json")
    rows = []

    def measure(mode, roles, change):
        batch = list(board(mode, roles))
        compare(batch, ref)
        rows.extend(dict(x, change=change) for x in batch)
        r.write(out / "swaps.json", rows)

    for role in ["monitor", "actuator"]:
        root = w / "systems" / role / "src"
        shutil.copyfile("experiments/p21/registry.rs", root / "registry.rs")
        p = root / "main.rs"
        s = (
            p.read_text()
            .replace(
                "use tt_modules::execution::{Events, Registry as Handlers};",
                "use tt_modules::execution::Events; mod registry;use registry::Sparse as Handlers;",
            )
            .replace("new(Handlers([", "new(Handlers::new([")
        )
        assert "Sparse as Handlers" in s
        p.write_text(s)
    measure("boot", "monitor,actuator", "sparse")
    root = w / "systems/gateway/src"
    for name in ["array", "schedule"]:
        shutil.copyfile("experiments/p21/" + name + ".rs", root / (name + ".rs"))
    p = root / "lib.rs"
    orig = p.read_text()
    errors = {}
    for token, a, b in [
        ("Fits<4, 1>", "type WaitQueue = Fifo<SLOTS>;", "type WaitQueue = Fifo<2>;"),
        ("Route<Wake>", ", Wake => Keep", ""),
        ("R > 0", "READERS: usize = 3", "READERS: usize = 0"),
    ]:
        assert a in orig
        p.write_text(orig.replace(a, b))
        cmd = [
            "cargo",
            "build",
            "--frozen",
            "-p",
            "tt-gateway",
            "--features",
            "boot",
            "--target",
            "thumbv7m-none-eabi",
            "--release",
        ]
        fail = sp.run(cmd, cwd=w, env=r.env, text=True, capture_output=True)
        assert fail.returncode and token in fail.stderr, fail.stderr
        errors[token] = [
            x.strip().replace(str(w), "<workspace>")
            for x in fail.stderr.splitlines()
            if token in x or "error[E" in x
        ][:4]
    r.write(out / "reject.json", errors)
    for q in ["ReadyQueue", "WaitQueue", "Scheduler"]:
        if q == "Scheduler":
            s = (
                orig[: orig.index("use tt_modules::scheduler")]
                + "mod schedule; use tt_modules::scheduler::assembly::Fifo; type WaitQueue=Fifo<SLOTS>;type Scheduler=schedule::Run;\n"
                + orig[orig.index("pub type ReaderSet") : orig.index("    let core =")]
                + "ReaderSet::new(Scheduler::default(),WaitQueue::default())\n}"
            )
        else:
            s = orig.replace("type " + q + " = Fifo", "type " + q + " = Array")
        assert s != orig
        p.write_text(
            s.replace(
                "pub const READERS", "mod array; use array::Array; pub const READERS"
            )
        )
        run("cargo", "test", "--frozen", "-p", "tt-gateway", "--tests")
        measure("boot,batch", "gateway", q)
    assert len(rows) == 10
