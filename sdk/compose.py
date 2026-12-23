"""Check, assemble and run an offline application package on ARM or IA-32."""

import argparse, json, os, re, shutil, subprocess as sp, sys, tempfile
from pathlib import Path
from catalog import ROOT, TARGET, TARGETS, ROLES, SCHEMA, package, plan


def create(kind, dest):
    name = dest.name
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", name):
        raise ValueError("use an ASCII Cargo package name")
    pool = kind == "pool"
    template = ROOT / "apps" / kind
    src = ROOT / "sdk/templates/pool.rs" if pool else template / "src/lib.rs"
    library = ROOT / "src/interfaces" if kind in ("sampler", "pool", "edge") else ROOT
    try:
        dep = Path(os.path.relpath(library, dest))
    except ValueError:
        dep = library
    name_dep = (
        "tt-interfaces" if kind in ("sampler", "pool", "edge") else "tinkertoy-rs"
    )
    dependency = (
        ""
        if kind == "thermal"
        else (f"{name_dep} = {{ path = {json.dumps(dep.as_posix())} }}")
    )
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "src").mkdir()
    shutil.copyfile(src, dest / "src/lib.rs")
    if not pool:
        shutil.copyfile(template / "system.toml", dest / "system.toml")
    (dest / "Cargo.toml").write_text(
        f"""[package]
name = "{name}"
version = "0.1.0"
edition = "2021"

[dependencies]
{dependency}
""",
        encoding="utf8",
        newline="\n",
    )


def build(path, output, platform="arm"):
    spec = plan(path, platform)
    target = spec["target"]
    quote = lambda p: json.dumps(p.resolve().as_posix(), ensure_ascii=False)

    def dep(key, folder, features=""):
        return f'{key} = {{ package = "{package(folder)}", path = {quote(folder)}{features} }}\n'

    manifest = f"""[package]
name = "iot-image"
version = "0.1.0"
edition = "2021"
[workspace]
[[bin]]
name = "iot-image"
path = {quote(ROOT/spec['entry'])}
[profile.release]
lto = true
codegen-units = 1
opt-level = "s"
panic = "abort"
[dependencies]
"""
    features = ", features = " + json.dumps(spec["features"])
    manifest += dep("tinkertoy-rs", ROOT, features) + dep("application", path)
    for name, folder in spec["dependencies"].items():
        manifest += dep(name, Path(folder))
    flags = [arg for cfg in spec["flags"] for arg in ("--cfg", cfg)]
    with tempfile.TemporaryDirectory(prefix="iot-") as tmp:
        work = Path(tmp)
        env = dict(os.environ)
        if platform == "ia32":
            env["CARGO_TARGET_I686_UNKNOWN_LINUX_GNU_RUSTFLAGS"] = (
                "-Crelocation-model=static -Ctarget-feature=-sse,-sse2"
            )
            flags += [
                "-Clinker=rust-lld",
                "-Clinker-flavor=ld.lld",
                "-Crelocation-model=static",
                "-Ctarget-feature=-sse,-sse2",
            ]
        if spec["assembly"]:
            link = work / "assembly.rs"
            link.write_text(spec["assembly"], encoding="utf8")
            env["ASSEMBLY"] = str(link)
        (work / "Cargo.toml").write_text(manifest, encoding="utf8")
        dest = work / "build"
        sp.run(
            [
                "cargo",
                "rustc",
                "--offline",
                "--target-dir",
                dest,
                "--target",
                target,
                "--release",
                "--bin",
                "iot-image",
                "--",
                "-Aunexpected_cfgs",
                *flags,
                "-Clink-arg=-T" + str(ROOT / spec["linker"]),
            ],
            check=True,
            cwd=work,
            env=env,
        )
        output.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(dest / target / "release/iot-image", output)
        print(output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("catalog")
    new = cmds.add_parser("new")
    new.add_argument("kind", choices=[*ROLES, "pool"])
    new.add_argument("path", type=Path)
    for op in ["check", "plan", "build", "run"]:
        sub = cmds.add_parser(op)
        sub.add_argument("path", type=Path)
        sub.add_argument("--platform", choices=TARGETS, default="arm")
        if op in ("build", "run"):
            sub.add_argument("-o", type=Path)
    a = parser.parse_args()
    if a.action == "catalog":
        return print(json.dumps(dict(targets=TARGETS, roles=SCHEMA), indent=2))
    path = a.path.resolve()
    if a.action == "new":
        return create(a.kind, path)
    if a.action == "check":
        return print(plan(path, a.platform)["config"])
    if a.action == "plan":
        return print(json.dumps(plan(path, a.platform), indent=2))
    elf = (a.o or path / "target" / "image.elf").resolve()
    if elf.suffix != ".elf":
        raise ValueError("output must end in .elf")
    build(path, elf, a.platform)
    if a.action == "run":
        if a.platform == "ia32":
            return sp.run(
                ["node", "platforms/ia32/stdio.mjs", str(elf)], cwd=ROOT, check=True
            )
        qemu = next(
            (ROOT / "target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"),
            "qemu-system-arm",
        )
        sp.run(
            [
                qemu,
                "-M",
                "lm3s811evb",
                "-cpu",
                "cortex-m3",
                "-display",
                "none",
                "-monitor",
                "none",
                "-serial",
                "null",
                "-serial",
                "stdio",
                "-kernel",
                elf,
            ],
            check=True,
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        sys.exit("compose: " + str(e))
    except sp.CalledProcessError as e:
        sys.exit(e.returncode)
