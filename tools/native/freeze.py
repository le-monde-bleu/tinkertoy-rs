"""N1 only. Capture the pre-migration Python reference from repository root."""

import ast, csv, hashlib, itertools, json, platform, subprocess as sp, sys, tomllib, tempfile
from pathlib import Path

sys.path[:0] = ["tools/route_a", "sdk", "tools/paper"]
import catalog, compose, model21 as m

PIN = "6ab3f0e4372546619b2c816e57063401ff15431b"
ROOT = Path.cwd()
OUT = Path("results/native/n1")
R36 = Path("results/paper/r36")


def cmd(*args):
    return sp.check_output(args).decode().strip()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def put(name, obj):
    f = OUT / name
    text = json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    assert ROOT.as_posix() not in text and "Users" not in text
    f.write_text(text, encoding="utf8", newline="\n")


def table(name, header, rows):
    with (OUT / name).open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)
    print(name, len(rows))


def tools():
    pins = json.loads((R36 / "inputs.json").read_bytes())
    assert len(pins) == 19
    for p, h in pins.items():
        assert sha(p) == h, p
    files = cmd("git", "ls-tree", "-r", "--name-only", PIN)
    files = sorted(p for p in files.splitlines() if p.endswith(".py"))
    assert len(files) == 169
    groups = {
        "sdk/catalog.py": "build:config",
        "sdk/compose.py": "build:driver",
        "sdk/component_model.py": "build:graph",
        "sdk/resource_contracts.py": "contracts:optional",
        "tools/build.py": "alternative:ARM",
        "tools/ia32.py": "alternative:IA32",
    }
    rows = []
    for p in files:
        tree = ast.parse(Path(p).read_bytes(), filename=p)
        imports = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports.update(a.name.split(".")[0] for a in n.names)
            if isinstance(n, ast.ImportFrom) and n.module:
                imports.add(n.module.split(".")[0])
        extra = imports - sys.stdlib_module_names
        if p.startswith("sdk/"):
            assert extra <= {"catalog", "resource_contracts", "component_model"}
        rows.append(
            [
                p,
                groups.get(p, "outside-sdk"),
                " ".join(sorted(imports - extra)),
                " ".join(sorted(extra)),
            ]
        )
    table("python.csv", "file responsibility stdlib other_imports", rows)
    lock = dict(
        commit=PIN,
        implementation=cmd("git", "rev-parse", PIN + "^"),
        tree=cmd("git", "rev-parse", PIN + "^{tree}"),
        inputs=pins,
        host=platform.platform(),
        python=platform.python_version(),
        rust=cmd("rustc", "-vV"),
        cargo=cmd("cargo", "-V"),
        node=cmd("node", "-v"),
        targets=cmd("rustup", "target", "list", "--installed").splitlines(),
        environment={
            "CARGO_NET_OFFLINE": "true",
            "CARGO_INCREMENTAL": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        profile={"lto": True, "opt-level": "s", "panic": "abort", "codegen-units": 1},
        sdk_command="cargo rustc --offline --target-dir <fresh> --target <target> --release --bin iot-image -- -Aunexpected_cfgs <cfg> <arch_flags> -Clink-arg=-T<linker>",
        ia32_flags=[
            "-Clinker=rust-lld",
            "-Clinker-flavor=ld.lld",
            "-Crelocation-model=static",
            "-Ctarget-feature=-sse,-sse2",
        ],
        ia32_env={
            "CARGO_TARGET_I686_UNKNOWN_LINUX_GNU_RUSTFLAGS": "-Crelocation-model=static -Ctarget-feature=-sse,-sse2"
        },
        sdk_blobs=cmd(
            "git",
            "ls-tree",
            "-r",
            PIN,
            "sdk",
            "Cargo.toml",
            "Cargo.lock",
            "board.ld",
            "platforms/ia32/link.ld",
        ).splitlines(),
    )
    put("toolchain.lock", lock)


DEST = {
    "edge": "Schedule.policy Clients.const Protocol.record Transport.queue Storage.pool",
    "sampler": "Protocol.record Transport.queue Endpoint.shared Endpoint.buffers Storage.pool",
    "monitor": "Bindings.registry",
    "actuator": "Bindings.registry",
    "gateway": "Formatter.impl",
    "thermal": "Urgent.policy",
    "pipeline": "Bindings.registry Tasks.controller Tasks.scheduler Inbox.queue Inbox.pool",
    "memory": "Heap.impl Controller.allocator Layout.alignment Layout.bytes",
    "scheduler": "Multi.levels Multi.queue Multi.retention Schedule.policy Multi.preempt Route.Create Route.Wake Route.Priority Route.SelfPriority Route.Tick Budget.quantum",
    "lifecycle": "Task.properties Task.initializer Task.finalizer Controller.exit",
}


def plans():
    fields = []
    plans = {}
    choices = {}
    for role in catalog.ROLES:
        app = Path("apps") / role
        cfg = catalog.config(app)
        for arch in catalog.TARGETS:
            p = catalog.plan(app, arch)
            p["dependencies"] = {
                k: Path(v).relative_to(ROOT).as_posix()
                for k, v in p["dependencies"].items()
            }
            plans[role + "/" + arch] = p
            if role in ("sampler", "edge", "lifecycle"):
                for mode in ("auto", "manual", "full"):
                    manual = (
                        ("both" if role == "lifecycle" else "none")
                        if mode == "manual"
                        else None
                    )
                    x = compose.checked_plan(app, arch, mode, manual=manual)
                    d = x["contracts"]
                    choices[f"{role}/{arch}/{mode}"] = dict(
                        guards=d["guards"],
                        decisions=d["decisions"],
                        facts=d["facts"],
                        assembly=x["assembly"].replace(ROOT.as_posix(), "<ROOT>"),
                    )
            else:
                try:
                    compose.checked_plan(app, arch, "full")
                except ValueError as exc:
                    assert "no R34 profile" in str(exc)
                else:
                    raise AssertionError(role)
        schema = catalog.SCHEMA[role]
        for section, spec in (
            schema.items() if role == "lifecycle" else [(role, schema)]
        ):
            for (field, values), dest in zip(
                spec.items(), DEST[section].split(), strict=True
            ):
                name = section + "." + field if role == "lifecycle" else field
                default = (cfg[section] if role == "lifecycle" else cfg)[field]
                fields.append(
                    [role, name, json.dumps(default), json.dumps(values), dest]
                )
        if role in ("edge", "sampler"):
            fields.append(
                [
                    role,
                    "backend",
                    "absent",
                    "external pool path",
                    "Cargo dependency + Storage",
                ]
            )
        if role == "pipeline":
            fields.append(
                [
                    role,
                    "backends",
                    "absent",
                    "overrides for second choice",
                    "Cargo dependencies + aliases",
                ]
            )
    table("role-map.csv", "role field default choices native_target", fields)
    put("plans.json", plans)
    put("decisions.json", choices)
    assert len(plans) == 16 and len(choices) == 18


def combinations():
    errors = m.negative()
    assert errors == json.loads(
        Path("results/route-a-model/model/negative.json").read_bytes()
    )
    put("negative.json", errors)
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        compose.create("pool", Path(tmp) / "external")
        for role in (
            "pipeline",
            "sampler",
            "edge",
            "monitor",
            "actuator",
            "gateway",
            "thermal",
            "lifecycle",
        ):
            p = Path(tmp) / role
            compose.create(role, p)
            fields = catalog.SCHEMA[role]
            if role == "lifecycle":
                cases = [(n, m.manifest(m.config(opts))) for n, opts in m.CASES.items()]
            else:
                cases = []
                for values in itertools.product(*fields.values()):
                    opts = dict(zip(fields, values))
                    if opts.get("pool") == "external":
                        opts["backend"] = "../external"
                    raw = (
                        'role = "'
                        + role
                        + '"\n'
                        + "".join(f"{k} = {json.dumps(v)}\n" for k, v in opts.items())
                    )
                    cases.append((str(len(cases)), raw))
            for label, raw in cases:
                (p / "system.toml").write_text(raw, encoding="utf8")
                config = tomllib.loads(raw)

                for arch in catalog.TARGETS:
                    try:
                        catalog.plan(p, arch)
                    except ValueError as exc:
                        assert (
                            role == "sampler"
                            and config["shared"]
                            and config["buffers"] > 1
                            and config["protocol"] != "Tagged"
                            and "overlapping" in str(exc)
                        )
                        status = str(exc)
                    else:
                        status = "plan"
                    rows.append(
                        [role, label, arch, json.dumps(config, sort_keys=True), status]
                    )
    table("candidates.csv", "role case arch config result", rows)


def contracts():
    with (R36 / "contracts.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 20
    data = []
    for r in rows:
        op = r["operation"]
        scope = (
            "async"
            if r["scenario"] == "async"
            else "ready" if op in {"admit", "choose", "withdraw", "rotate"} else "stack"
        )
        stage = "N5" if scope == "async" else "N4"
        data.append(
            [
                scope,
                op,
                r["authority"],
                r["guarantees"],
                r["inputs"],
                r["source"],
                r["digest"],
                stage,
            ]
        )
    table(
        "contracts.csv",
        "scope operation authority obligations invalidated_by source digest stage",
        data,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    OUT.mkdir(parents=True, exist_ok=True)
    sp.run(
        [
            "git",
            "diff",
            "--exit-code",
            PIN,
            "--",
            "sdk",
            "src",
            "platforms",
            "apps",
            "components",
            "Cargo.toml",
            "Cargo.lock",
            "board.ld",
        ],
        check=True,
    )
    tools()
    plans()
    contracts()
    combinations()
