"""Single source for image entry points, component options and type bindings."""

from pathlib import Path
import json, re, tomllib, os
import component_model as model

ROOT = Path(__file__).resolve().parents[1]
TARGET = "thumbv7m-none-eabi"
ROLES = {
    "edge": "platforms/arm/edge.rs",
    "lifecycle": "platforms/arm/configured.rs",
    "pipeline": "platforms/arm/pipeline.rs",
    "monitor": "platforms/arm/sensor.rs",
    "actuator": "platforms/arm/actuator.rs",
    "gateway": "platforms/arm/gateway.rs",
    "sampler": "platforms/arm/sampler.rs",
    "thermal": "platforms/arm/thermal.rs",
}
SCHEMA = {
    "edge": {
        "scheduler": ("cooperative", "preempt"),
        "clients": (1, 2),
        "protocol": ("Tagged",),
        "queue": ("Ring", "Shift"),
        "pool": ("slots", "external"),
    },
    "lifecycle": model.SCHEMA,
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
    "thermal": {"scheduler": ("urgent",)},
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
    if role == "lifecycle":
        model.validate(c)
        package(path)
        return c
    fields = SCHEMA[role]
    extra = c.keys() - fields.keys() - {"role"}
    if role in ("edge", "sampler") and c.get("pool") == "external":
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
    nodes = model.components(c, platform)
    graph = {n["provides"]: n for n in nodes}
    selected = {k: v["implementation"] for k, v in graph.items()}
    role = selected["application"]
    flags = ["app_" + role]
    if platform == "ia32":
        flags.append(role)
    if selected.get("registry") in ("fixed", "replace"):
        flags.append("route_" + selected["registry"])
    deps = {}
    link = ""
    if role == "edge":
        flags.append("route_interaction")
        if selected["scheduler"] == "preempt":
            flags.append("edge_preempt")
        if selected["clients"] == 2:
            flags.append("edge_dual")
        deps["control"] = str(ROOT / "components/control")
        if selected["queue"] == "Shift":
            flags.append("edge_shift")
        if selected["pool"] == "external":
            flags.append("edge_external")
            deps["backend"] = str((path / graph["pool"]["path"]).resolve())
    if role == "thermal":
        flags.append("route_fixed")
        deps["urgent"] = str(ROOT / "components/urgent")
    if role == "sampler":
        flags.append("route_interaction")
        storage = "tinkertoy_rs::modules::Slots"
        if selected["pool"] == "external":
            deps["backend"] = str((path / graph["pool"]["path"]).resolve())
            storage = "backend::Storage"
        link = f"type Storage={storage};\n" + endpoint(
            selected["queue"],
            selected["protocol"],
            graph["protocol"]["resources"]["shared"],
            graph["protocol"]["resources"]["buffers"],
        )
    if role == "pipeline":
        bits = [selected[k] == v[1] for k, v in SCHEMA[role].items()]
        for name, field, on in zip(MODULES, SCHEMA[role], bits, strict=True):
            if on:
                override = graph[field].get("path")
                location = (
                    ROOT / "components" / name if override is None else path / override
                )
                package(location)
                deps[name] = str(location.resolve())
        r, t, s, f, b = module_types(bits)
        link = f"fn pipeline()->u8{{application::run::<{r},{f},{b},{t}<{s}>>()}}\n"
    features = ["fmt-http"] if selected.get("formatter") == "fmt" else []
    if role in ("edge", "sampler"):
        features.append("contracts")
    entry = ROLES[role] if platform == "arm" else "platforms/ia32/apps.rs"
    if role == "lifecycle":
        entry = f"platforms/{platform}/configured.rs"
        link = model.generate(nodes)
        if selected["queue"] == "sparse":
            flags.append('feature="alloc"')
            features.append("alloc")
            if selected["heap"] == "buddy":
                flags.append("heap_buddy")
            if selected["heap"] == "bitmap":
                flags.append("heap_bitmap")
    return dict(
        components=nodes,
        platform=platform,
        target=TARGETS[platform],
        role=role,
        config=c,
        entry=entry,
        linker="board.ld" if platform == "arm" else "platforms/ia32/link.ld",
        flags=flags,
        dependencies=deps,
        assembly=link,
        features=features,
    )
