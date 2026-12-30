"""From repository root, run the independent projects in a disposable workspace."""

from pathlib import Path as P
import sys, subprocess as sp, tempfile, shutil, json, re

sys.path.insert(0, "experiments/p19")
from common import r, inspect, arm

if not __debug__:
    raise RuntimeError
base = "85fa0f2ddc40becaf8ee5945a754085703c2854b"
out = P("experiments/p22/results")
out.mkdir(exist_ok=True)
pc = "i686-unknown-linux-gnu"
roles = "monitor actuator gateway sampler pipeline lifecycle thermal edge".split()


def key(x):
    return x["target"], (
        "word" if x["role"] == "gateway" and not x["pool"] else x["role"]
    )


def run(*args, **env):
    return sp.check_output(args, cwd=w, env=dict(r.env, **env), encoding="utf8")


def node(script, names="monitor,actuator,gateway", batch=False):
    data = json.loads(
        run(
            "node",
            "experiments/" + script + ".mjs",
            r.deps,
            P9_ONLY="arm,pc,p9," + names,
            GATEWAY_BATCH=str(int(batch)),
        )
    )
    if script == "p15/check":
        return [dict(x, role="sampler") for x in data]
    return data["results"] if isinstance(data, dict) else data


def collect(rows, change=None):
    for x in rows:
        file = w / "target" / x["target"] / "release" / x["role"]
        inspect(file, x)
        old = ref[key(x)]
        for field in ("normalized", "tx", "output", "stacks"):
            if field in old:
                assert x[field] == old[field], (key(x), field)
        if not change:
            assert sorted(x["pool"].values()) == sorted(old["pool"].values())
        else:
            x["change"] = {
                "thermal": "sparse",
                "edge": "full",
                "lifecycle": "array",
                "pipeline": "ring",
            }.get(x["role"], change)
            if x["role"] in ("edge", "sampler"):
                assert list(x["pool"].values()) == [20]
        rows_out.append(x)
    r.write(out / ("swaps.json" if change else "after.json"), rows_out)


def prepare():
    for name in ".cargo foundation modules composition apps systems".split():
        shutil.copytree(name, w / name, ignore=shutil.ignore_patterns("target", ".git"))
    for (
        name
    ) in "Cargo.toml Cargo.lock experiments/machine.mjs experiments/p1/baseline.json experiments/p9/check.mjs experiments/p15/check.mjs experiments/p19/work.mjs".split():
        (w / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, w / name)


def check():
    meta = json.loads(
        run("cargo", "metadata", "--frozen", "--all-features", "--format-version=1")
    )
    pkgs = {p["name"]: p for p in meta["packages"]}
    deps = {}
    for n in roles:
        p = pkgs["tt-" + n]
        assert [t["name"] for t in p["targets"] if "bin" in t["kind"]] == [n]
        names = sorted(d["name"] for d in p["dependencies"])
        assert not set(names) & {"tt-" + m for m in roles + ["mixed", "smoke"]}
        apps = {
            P(d["path"]).name
            for d in p["dependencies"]
            if P(d["path"]).parent == w / "apps"
        }
        assert apps == ({n, "thermal", "sampler"} if n == "edge" else {n}), (n, apps)
        deps[n] = names
    r.write(out / "dependencies.json", deps)
    log = run(
        "cargo",
        "test",
        "--workspace",
        "--features",
        "tt-composition/machine",
        "--lib",
        "--tests",
        "--frozen",
    )
    tests = re.findall(r"^test (.+) \.\.\. ok$", log, re.M)
    assert len(tests) >= 72, len(tests)
    r.write(out / "host.json", sorted(tests))
    collect(node("p19/work"))
    collect(node("p15/check"))
    collect(node("p9/check"))
    collect(node("p9/check", "gateway", True))
    assert len(rows_out) == len(ref) == 18 and {key(x) for x in rows_out} == ref.keys()


def swaps():
    def folder(n):
        return w / "systems" / n / "src"

    def provider(n, fixture):
        text = P("experiments/p21", fixture + ".rs").read_text()
        (folder(n) / (fixture + ".rs")).write_text(
            text.replace("tt_mixed", "tt_stages")
        )

    def change(n, old, new):
        p = folder(n) / "main.rs"
        text = p.read_text()
        assert text.count(old) == 1
        p.write_text(text.replace(old, new))

    for n in ("monitor", "actuator", "thermal"):
        provider(n, "registry")
        statement = "use tt_modules::execution::"
        events = n != "thermal"
        change(
            n,
            statement
            + (
                "{Events, Registry as Handlers};" if events else "Registry as Handlers;"
            ),
            (statement + "Events;" if events else "")
            + "mod registry;use registry::Sparse as Handlers;",
        )
        change(n, "new(Handlers([", "new(Handlers::new([")
    provider("pipeline", "jobs")
    change("pipeline", "type Jobs = transfer::Fifo;", "mod jobs;type Jobs=jobs::Ring;")
    provider("lifecycle", "array")
    change(
        "lifecycle",
        "type ReadyQueue = Fifo<2>;",
        "mod array;type ReadyQueue=array::Array<2>;",
    )
    change("edge", "type Mode = Auto;", "type Mode=tt_modules::services::full::All;")
    change(
        "sampler", "type Port = Direct;", "type Port=tt_modules::services::full::Split;"
    )
    collect(node("p19/work"), "work")
    collect(node("p15/check"), "split")
    collect(node("p9/check", "monitor,actuator"), "sparse")
    p = folder("gateway") / "lib.rs"
    orig = p.read_text()
    provider("gateway", "array")
    provider("gateway", "schedule")
    alt = "mod array;use array::Array;\n"
    for which in ("ReadyQueue", "WaitQueue", "Scheduler"):
        if which == "Scheduler":
            text = (
                orig[: orig.index("use tt_modules")]
                + alt
                + "mod schedule;use tt_modules::scheduler::assembly::Fifo;type WaitQueue=Fifo<SLOTS>;type Scheduler=schedule::Run;\n"
                + orig[orig.index("pub type ReaderSet") :]
            )
            text = (
                text[: text.index("let core =")]
                + "Self::new(Scheduler::default(),WaitQueue::default())\n}}\n"
            )
        else:
            text = orig.replace(
                "type " + which + " = Fifo", alt + "type " + which + " = Array"
            )
        assert text != orig
        p.write_text(text)
        run("cargo", "test", "--frozen", "-p", "tt-gateway", "--tests")
        collect(node("p9/check", "gateway", True), which)
    assert len(rows_out) == 20
    rejected = {}
    for token, old, new in [
        ("Fits", "type WaitQueue = Fifo<SLOTS>;", "type WaitQueue = Fifo<2>;"),
        ("Wake", ", Wake => Keep", ""),
    ]:
        assert old in orig
        p.write_text(orig.replace(old, new))
        proc = sp.run(
            ["cargo", "check", "--frozen", "-p", "tt-gateway", "--lib"],
            cwd=w,
            env=r.env,
            capture_output=True,
        )
        errors = proc.stderr.decode()
        assert (
            proc.returncode
            and ("Fits<4, 1>" if token == "Fits" else "Route<Wake>") in errors
            and "error[E" in errors
        ), errors
        rejected[token] = [
            s for s in errors.splitlines() if s.startswith("error[E") or token in s
        ][:5]
    r.write(out / "rejected.json", rejected)


def paired():
    # Use the same absolute source path for both builds (panic locations).
    import tarfile, io

    products = "Cargo.toml Cargo.lock .cargo foundation composition modules systems apps".split()
    folder = w / "paired"
    for old in [True, False]:
        folder.mkdir()
        if old:
            data = sp.check_output(["git", "archive", base, *products])
            with tarfile.open(fileobj=io.BytesIO(data)) as files:
                for item in files:
                    if item.isfile():
                        dest = folder / item.name
                        assert folder in dest.resolve().parents
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(files.extractfile(item).read())
        else:
            for name in products:
                if P(name).is_dir():
                    shutil.copytree(
                        name, folder / name, ignore=shutil.ignore_patterns("target")
                    )
                else:
                    shutil.copyfile(name, folder / name)
        records = []
        for target in [arm, pc]:
            for batch in [False, True]:
                names = ["gateway"] if batch else roles
                packages = sorted(
                    set(
                        (
                            (
                                "irrigation"
                                if n in roles[:3]
                                else "sampler" if n == "sampler" else "workloads"
                            )
                            if old
                            else n
                        )
                        for n in names
                    )
                )
                args = [v for n in packages for v in ("-p", "tt-" + n)]
                sp.run(
                    [
                        "cargo",
                        "build",
                        "--quiet",
                        "--release",
                        "--frozen",
                        "--target",
                        target,
                        *args,
                        "--features",
                        "boot,batch" if batch else "boot",
                        "--bin=gateway" if batch else "--bins",
                    ],
                    cwd=folder,
                    env=r.env,
                    check=True,
                )
                for n in names:
                    path = folder / "target" / target / "release" / n
                    x = dict(role=n, target=target, sha256=r.sha(path))
                    inspect(path, x)
                    records.append(x)
        r.write(out / ("before.json" if old else "paired.json"), records)
        folder.rename(w / ("baseline" if old else "current"))


def isolated():
    # Materialize only the selected package, shared code and its dependency closure.
    meta = json.loads(
        sp.check_output(
            ["cargo", "metadata", "--format-version=1", "--all-features", "--frozen"]
        )
    )
    crates = {p["name"]: p for p in meta["packages"]}
    root = P.cwd()
    reports = {}
    for n in roles:
        keep = set()

        def visit(pkg):
            if pkg in keep:
                return
            keep.add(pkg)
            for d in crates[pkg]["dependencies"]:
                visit(d["name"])

        visit("tt-" + n)
        with tempfile.TemporaryDirectory(dir=w) as temp:
            dest = P(temp)
            dirs = sorted(
                P(crates[k]["manifest_path"]).parent.relative_to(root).as_posix()
                for k in keep
            )
            assert not (set(dirs) & {"systems/" + m for m in roles if m != n})
            for name in dirs + [".cargo"]:
                shutil.copytree(
                    name, dest / name, ignore=shutil.ignore_patterns("target")
                )
            for shared in (
                ["event_port"]
                if n in ("monitor", "actuator")
                else ["alarm"] if n in ("edge", "thermal") else []
            ):
                path = P("systems/shared", shared + ".rs")
                (dest / path.parent).mkdir(exist_ok=True, parents=True)
                shutil.copyfile(path, dest / path)
            manifest = P("Cargo.toml").read_text()
            (dest / "Cargo.toml").write_text(
                re.sub(
                    r"members = \[.*?\]",
                    "members = " + json.dumps(dirs),
                    manifest,
                    flags=re.S,
                )
            )
            sp.run(
                ["cargo", "generate-lockfile", "--offline"],
                cwd=dest,
                env=r.env,
                check=True,
            )
            sp.run(
                [
                    "cargo",
                    "build",
                    "--release",
                    "--quiet",
                    "--frozen",
                    "--manifest-path",
                    "systems/" + n + "/Cargo.toml",
                    "--features",
                    "boot,batch" if n == "gateway" else "boot",
                    "--target",
                    arm,
                ],
                cwd=dest,
                env=r.env,
                check=True,
            )
            image = dest / "target" / arm / "release" / n
            x = dict(target=arm, role=n, sha256=r.sha(image), sources=dirs)
            inspect(image, x)
            reports[n] = x
            r.write(out / "isolated.json", reports)


with tempfile.TemporaryDirectory(dir=P.home(), prefix="p22-") as tmp:
    w = P(tmp)
    ref = {
        key(x): x
        for x in json.loads(
            sp.check_output(
                ["git", "show", base + ":experiments/p21/results/after.json"]
            )
        )
    }
    rows_out = []
    jobs = sys.argv[1:] or ["paired", "default", "swaps", "isolated"]
    if not set(jobs) <= {"paired", "isolated", "default", "swaps"}:
        raise SystemExit("unknown experiment")
    if "isolated" in jobs:
        isolated()
    if "paired" in jobs:
        paired()
    if "default" in jobs or "swaps" in jobs:
        prepare()
    if "default" in jobs:
        check()
    if "swaps" in jobs:
        rows_out.clear()
        swaps()

if not sys.argv[1:]:
    sp.run([sys.executable, "-B", "experiments/p22/audit.py"], check=True)
