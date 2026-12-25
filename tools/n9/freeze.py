"""Freeze tracked N8 sources and index archived tests; no historical execution."""

import csv, hashlib, io, json, re, subprocess as sp, tarfile, tomllib
from collections import Counter
from pathlib import Path as P

assert __debug__
base = "f0f9c7a2eb5887b6dd91466b1f09bbb675dbe208"
old = P("results/native/n8")
out = P("results/open-assembly/n9")
out.mkdir(parents=True, exist_ok=True)


def cmd(*args):
    return sp.check_output(args, text=True).strip()


def save(name, x):
    (out / name).write_text(
        json.dumps(x, indent=2, sort_keys=True) + "\n", newline="\n"
    )


def table(name, items):
    with (out / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(f):
    return json.loads(f.read_bytes())


sp.run(["python", "-B", "tools/n8/verify.py"], check=True)
assert cmd("git", "rev-parse", base + "^{tree}") == cmd("git", "rev-parse", base + ":")
roots = [
    "systems",
    "src",
    "platforms",
    "apps",
    "components",
    "host/contract-check",
    "examples/n7",
    "tools/n7/export.ps1",
    "Cargo.toml",
    "board.ld",
]
blob = sp.check_output(["git", "archive", base, "--", *roots])
with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
    files = {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def group(n):
    if "/vendor/" in n:
        return "vendor"
    if "/tests/" in n:
        return "tests"
    if n == "systems/lifecycle/src/audit.rs":
        return "tests"
    if n in (
        "systems/lifecycle/src/recipe.rs",
        "systems/thermal/src/main.rs",
        "systems/lifecycle/src/board.rs",
        "systems/gateway/src/arm.rs",
    ):
        return "bindings"
    if n.startswith("apps/"):
        return "applications"
    if n.startswith("src/"):
        return "core"
    if n.startswith("components/"):
        return "components"
    if n.startswith("host/"):
        return "checker"
    if n.startswith("platforms/arm/") and "/board/" not in n:
        return "legacy_entry"
    if n in ["platforms/ia32/configured.rs", "platforms/ia32/kernel.rs"]:
        return "legacy_entry"
    if n.startswith("platforms/"):
        return "ports_mixed"
    if P(n).name in ("role-build.rs", "build.rs", "checked.rs"):
        return "build"
    if n.startswith(
        ("systems/common/", "systems/field/", "systems/requests/", "systems/staging/")
    ):
        return "bindings"
    return "examples"


budget = ["core", "components", "ports_mixed", "bindings", "build", "checker"]
lines = Counter()
ids = []
roles = []
deps = []
rx = re.compile(
    r"(?i)role|cargo_pkg_name|app_|monitor|moisture|actuator|gateway|pipeline|thermal|sampler|edge\b|lifecycle|field.meter|\bmeter\b|service\(|\bINPUTS\b|image-|(?:^|\s)path\s*=|cfg.*route_|route_(?:fixed|replace)"
)


def goal(n):
    if n.startswith("host/"):
        return (
            "N14",
            "evidence and selection",
            "vary provider/target/edge; stale evidence must fail",
        )
    if n.endswith(".mjs"):
        return ("N16", "emulator only", "arbitrary ELF name")
    if n.endswith(".ps1"):
        return ("N15", "export layout", "remove example sources")
    if n.endswith("build.rs") or n.endswith("checked.rs"):
        return ("N10", "link and cfg selection", "rename and remove marker")
    if n.startswith("platforms/"):
        return ("N10/N12", "board adaptation", "IRQ, switch and route replay")
    if n.startswith("src/"):
        return (
            "N11/N12",
            "core or domain-specific API",
            "third-party typed implementation",
        )
    if group(n) == "bindings":
        return ("N11/N13", "flow or protocol", "change consumer and service")
    return ("N15", "consumer or manifest", "independent consumer build")


for n, raw in sorted(files.items()):
    if "/vendor/" in n:
        continue
    text = raw.decode("utf8")
    g = group(n)
    if n.endswith((".rs", ".s", ".S")) and not n.startswith("examples/"):
        live = [
            l.strip()
            for l in text.splitlines()
            if l.strip() and not l.strip().startswith("//")
        ]
        lines[g] += len(live)
        ids.append(
            dict(
                file=n,
                scope=g,
                budget=int(g in budget),
                lines=len(live),
                traits=sum(
                    bool(re.search(r"\bpub\s+(?:unsafe\s+)?trait\s", l)) for l in live
                ),
                macros=sum("macro_rules!" in l for l in live),
                unsafe=sum(bool(re.search(r"\bunsafe\b", l)) for l in live),
                asm=sum(bool(re.search(r"\b(?:global_)?asm!", l)) for l in live),
                assembly=len(live) if n.endswith(".s") else 0,
                sha256=sha(raw),
            )
        )
    if n.endswith("Cargo.toml"):
        doc = tomllib.loads(text)
        for k in ("dependencies", "build-dependencies"):
            for key, v in doc.get(k, {}).items():
                val = v if isinstance(v, dict) else {}
                target = val.get("package", key)
                deps.append(
                    dict(
                        manifest=n,
                        section=k,
                        alias=key,
                        package=target,
                        path=val.get("path", "registry"),
                        optional=val.get("optional", False),
                    )
                )
    if not n.endswith((".rs", ".toml", ".ps1", ".mjs", ".s", ".ld")):
        continue
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith(("//", "# ")):
            continue
        if rx.search(line):
            phase, reason, test = goal(n)
            roles.append(
                dict(
                    file=n,
                    line=i,
                    source=line.strip(),
                    area=reason,
                    owner=phase,
                    check=test,
                )
            )
table("scope.csv", ids)
table("inventory.csv", roles)
table("dependencies.csv", deps)
assert (
    sum(lines.values())
    == sum(x["lines"] for k, x in load(old / "scope.json").items() if k != "vendor")
    == 11442
)
b = sum(lines[g] for g in budget)


def total(k):
    return sum(row[k] for row in ids if row["budget"])


save(
    "budget.json",
    dict(
        by_scope=lines,
        B=b,
        maximum=b + b // 10,
        additional=b // 10,
        runtime=b - lines["build"] - lines["checker"],
        public_trait_lines=total("traits"),
        macro_rules_lines=total("macros"),
        unsafe_lines=total("unsafe"),
        asm_lines=total("asm"),
        assembly=total("assembly"),
        scripts=sum(row["scope"] == "build" for row in ids),
        manifest_edges=len(deps),
        framework_dependencies=sum(
            row["manifest"] == "Cargo.toml"
            or row["manifest"].startswith(
                (
                    "src/",
                    "components/",
                    "host/",
                    "systems/requests/",
                    "systems/staging/",
                )
            )
            for row in deps
        ),
        lexical_candidates=len(roles),
        candidate_files=len(set(x["file"] for x in roles)),
    ),
)
groups = []
for name, count, key in [
    ("regression-map.csv", 59, "group"),
    ("miri-map.csv", 68, "environment"),
    ("n7/coverage.csv", 238, "evidence"),
    ("n6/decisions.csv", 582, "role"),
    ("n6/invalidations.csv", 126, "case"),
    ("contract-map.csv", 20, "scope"),
]:
    f = old / name
    data = list(csv.DictReader(f.read_text().splitlines()))
    assert len(data) == count
    for value, num in sorted(Counter(row[key] for row in data).items()):
        groups.append(
            dict(
                path=name, field=key, value=value, rows=num, sha256=sha(f.read_bytes())
            )
        )
table("baseline.csv", groups)
save(
    "base.json",
    dict(
        commit=base,
        tree=cmd("git", "rev-parse", base + "^{tree}"),
        manifest=sha((old / "manifest.json").read_bytes()),
        rustc=cmd("rustc", "-Vv"),
        cargo=cmd("cargo", "-V"),
        miri=cmd("cargo", "+nightly-2025-02-01", "miri", "--version"),
        node=cmd("node", "--version"),
        qemu=cmd(
            str(next(P("target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"))),
            "--version",
        ),
        v86=sha(P("target/ia32/node_modules/v86/build/v86.wasm").read_bytes()),
        bios=sha(P("target/ia32/seabios.bin").read_bytes()),
    ),
)
print((out / "budget.json").read_text())
