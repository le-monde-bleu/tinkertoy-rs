"""Build an offline ARM image from a downstream Cargo package and system.toml."""

import argparse, json, os, re, shutil, subprocess as sp, sys, tempfile, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = "thumbv7m-none-eabi"
ROLES = {
    "monitor": "examples/sensor.rs",
    "actuator": "examples/actuator.rs",
    "gateway": "examples/gateway.rs",
    "sampler": "tools/route_a/interaction/client.rs",
}
SCHEMA = {
    "monitor": {"registry": ("full", "replace")},
    "actuator": {"registry": ("full", "fixed", "replace")},
    "gateway": {"formatter": ("compact", "fmt")},
    "sampler": {
        "protocol": ("Tagged", "OneShot", "Draining"),
        "queue": ("Shift", "Ring"),
        "shared": (True, False),
        "buffers": (1, 2),
        "pool": ("slots", "external"),
    },
}


def package(path):
    info = tomllib.loads((path / "Cargo.toml").read_text(encoding="utf8"))
    name = info.get("package", {}).get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        raise ValueError(f"package.name invalid in {path}")
    if not (path / "src/lib.rs").is_file():
        raise ValueError(f"missing {path}/src/lib.rs")
    return name


def config(path):
    c = tomllib.loads((path / "system.toml").read_text(encoding="utf8"))
    role = c.get("role")
    if not isinstance(role, str) or role not in ROLES:
        raise ValueError("role: choose " + ", ".join(ROLES))
    fields = SCHEMA[role]
    extra = c.keys() - fields.keys() - {"role"}
    if role == "sampler" and c.get("pool") == "external":
        extra.discard("backend")
        if not isinstance(c.get("backend"), str) or not c["backend"]:
            raise ValueError("pool=external requires backend path")
        package(path / c["backend"])
    if extra:
        raise ValueError("unexpected fields: " + ", ".join(sorted(extra)))
    for k, choices in fields.items():
        v = c.get(k)
        if type(v) is not type(choices[0]) or v not in choices:
            raise ValueError(f"{role}.{k}: expected one of {choices}, got {v!r}")
    if (
        role == "sampler"
        and c["shared"]
        and c["buffers"] == 2
        and c["protocol"] != "Tagged"
    ):
        raise ValueError(
            "sampler.protocol: overlapping clients require wire tags (Tagged)"
        )
    package(path)
    return c


def create(kind, dest):
    name = dest.name
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", name):
        raise ValueError("use an ASCII Cargo package name")
    pool = kind == "pool"
    template = ROOT / "apps" / kind
    src = ROOT / "sdk/templates/pool.rs" if pool else template / "src/lib.rs"
    try:
        dep = Path(os.path.relpath(ROOT, dest))
    except ValueError:
        dep = ROOT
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
tinkertoy-rs = {{ path = {json.dumps(dep.as_posix())} }}
""",
        encoding="utf8",
        newline="\n",
    )


def build(path, output):
    c = config(path)
    role = c["role"]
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
path = {quote(ROOT/ROLES[role])}
[profile.release]
lto = true
codegen-units = 1
opt-level = "s"
panic = "abort"
[dependencies]
"""
    features = ', features = ["fmt-http"]' if c.get("formatter") == "fmt" else ""
    manifest += dep("tinkertoy-rs", ROOT, features) + dep("application", path)
    flags = ["--cfg", "app_" + role]
    if c.get("registry") in ("fixed", "replace"):
        flags += ["--cfg", "route_" + c["registry"]]
    with tempfile.TemporaryDirectory(prefix="iot-") as tmp:
        work = Path(tmp)
        env = dict(os.environ)
        if role == "sampler":
            flags += ["--cfg", "route_interaction"]
            storage = "tinkertoy_rs::modules::Slots"
            if c["pool"] == "external":
                manifest += dep("backend", path / c["backend"])
                storage = "backend::Storage"
            link = work / "link.rs"
            link.write_text(
                f"""type Storage={storage};
type Link=tinkertoy_rs::interaction::Endpoint<
    tinkertoy_rs::transfer::{c["protocol"]},
    tinkertoy_rs::request::{c["queue"]}<tinkertoy_rs::interaction::Message>,
    {str(c["shared"]).lower()},{c["buffers"]}>;
"""
            )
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
                TARGET,
                "--release",
                "--bin",
                "iot-image",
                "--",
                "-Aunexpected_cfgs",
                *flags,
                "-Clink-arg=-T" + str(ROOT / "board.ld"),
            ],
            check=True,
            cwd=work,
            env=env,
        )
        output.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(dest / TARGET / "release/iot-image", output)
        print(output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    new = cmds.add_parser("new")
    new.add_argument("kind", choices=[*ROLES, "pool"])
    new.add_argument("path", type=Path)
    for op in ["check", "build", "run"]:
        sub = cmds.add_parser(op)
        sub.add_argument("path", type=Path)
        if op != "check":
            sub.add_argument("-o", type=Path)
    a = parser.parse_args()
    path = a.path.resolve()
    if a.action == "new":
        return create(a.kind, path)
    if a.action == "check":
        return print(config(path))
    elf = (a.o or path / "target" / "image.elf").resolve()
    if elf.suffix != ".elf":
        raise ValueError("output must end in .elf")
    build(path, elf)
    if a.action == "run":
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
