"""Single source for image entry points, component options and type bindings."""

from pathlib import Path
import json, re, tomllib, os

ROOT = Path(__file__).resolve().parents[1]
TARGET = "thumbv7m-none-eabi"
ROLES = {
    "pipeline": "platforms/arm/pipeline.rs",
    "monitor": "platforms/arm/sensor.rs",
    "actuator": "platforms/arm/actuator.rs",
    "gateway": "platforms/arm/gateway.rs",
    "sampler": "platforms/arm/sampler.rs",
}
SCHEMA = {
    "pipeline": {
        "registry": ("dense", "sparse"),
        "controller": ("dynamic", "fixed"),
        "scheduler": ("multi", "scan"),
        "queue": ("shift", "circular"),
        "pool": ("slots", "bitmap"),
    },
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
    if role == "pipeline":
        extra.discard("backends")
        overrides = c.get("backends", {})
        if not isinstance(overrides, dict):
            raise ValueError("backends must be a table")
        for field, folder in overrides.items():
            if (
                field not in fields
                or c.get(field) != fields[field][1]
                or not isinstance(folder, str)
            ):
                raise ValueError(f"invalid backend selection: {field}")
            package(path / folder)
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


TARGETS = {"arm": TARGET, "ia32": "i686-unknown-linux-gnu"}
MODULES = ("table", "fixed", "scan", "fifo", "pool")


def module_types(bits, q=2, p=2):
    r, t, s, f, b = bits
    return [
        "table::Sparse" if r else "tinkertoy_rs::events::Registry<3>",
        "fixed::Fixed" if t else "tinkertoy_rs::modules::Dynamic",
        "scan::Scan" if s else "tinkertoy_rs::scheduler::Multi<2,4,true>",
        (
            f"fifo::Circular<tinkertoy_rs::modules::Job,{q}>"
            if f
            else "tinkertoy_rs::request::Shift<tinkertoy_rs::modules::Job>"
        ),
        f"pool::Bitmap<{p}>" if b else "tinkertoy_rs::modules::Slots",
    ]


def endpoint(q, p, m, b):
    return f"type Link = tinkertoy_rs::interaction::Endpoint<\n    tinkertoy_rs::transfer::{p},\n    tinkertoy_rs::request::{q}<tinkertoy_rs::interaction::Message>,\n    {str(m).lower()}, {b}>;\n"


def plan(path, platform):
    c = config(path)
    role = c["role"]
    flags = ["app_" + role]
    if platform == "ia32":
        flags.append(role)
    if c.get("registry") in ("fixed", "replace"):
        flags.append("route_" + c["registry"])
    deps = {}
    link = ""
    if role == "sampler":
        flags.append("route_interaction")
        storage = "tinkertoy_rs::modules::Slots"
        if c["pool"] == "external":
            deps["backend"] = str((path / c["backend"]).resolve())
            storage = "backend::Storage"
        link = f"type Storage={storage};\n" + endpoint(
            c["queue"], c["protocol"], c["shared"], c["buffers"]
        )
    if role == "pipeline":
        bits = [c[k] == v[1] for k, v in SCHEMA[role].items()]
        for name, field, on in zip(MODULES, SCHEMA[role], bits, strict=True):
            if on:
                override = c.get("backends", {}).get(field)
                location = (
                    ROOT / "components" / name if override is None else path / override
                )
                package(location)
                deps[name] = str(location.resolve())
        r, t, s, f, b = module_types(bits)
        link = f"fn pipeline()->u8{{application::run::<{r},{f},{b},{t}<{s}>>()}}\n"
    return dict(
        platform=platform,
        target=TARGETS[platform],
        role=role,
        config=c,
        entry=ROLES[role] if platform == "arm" else "platforms/ia32/apps.rs",
        linker="board.ld" if platform == "arm" else "platforms/ia32/link.ld",
        flags=flags,
        dependencies=deps,
        assembly=link,
        features=["fmt-http"] if c.get("formatter") == "fmt" else [],
    )
