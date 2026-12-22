"""Run from repository root with .emu, QEMU and thumbv7m-none-eabi installed."""

import csv
import hashlib
import inspect
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from itertools import combinations

from routes import Route, infer, handwritten, config, resolve, SOURCES, CALLS
from unittest.mock import patch
from run import FLAGS, TOOLS, sections

sys.path.insert(0, str(TOOLS.parent.resolve()))
from board import irrigation, layout

OUT = Path(os.environ.get("ROUTE_RESULTS", "results/2026-12-21-routing"))
BUILD = Path("target/route-a-routing")
ARM = BUILD / "libtinkertoy_rs.rlib"
HOST = BUILD / "host/libtinkertoy_rs.rlib"


def run(cmd, **kwargs):
    subprocess.run(cmd, check=True, **kwargs)


def table(name, fields, rows):
    with (OUT / name).open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(fields.split(","))
        w.writerows(rows)


def decision(fn, route):
    try:
        return fn(route)
    except ValueError:
        return "reject"


def firmware(route, policy, path, test=False):
    src = "sensor" if route.source == "monitor" else "actuator"
    extra = ["--cfg", "route_test"] if test else []
    run(
        FLAGS
        + [
            f"platforms/arm/{src}.rs",
            "-Clto",
            "-Clink-arg=-Tboard.ld",
            "--extern",
            f"tinkertoy_rs={ARM}",
            *config(route, policy),
            *extra,
            "-o",
            path,
        ]
    )


def sampler(route, policy, path, host=False, negative=False):
    desc = path.with_suffix(".rs")
    desc.write_text(config(route, policy), encoding="utf8")
    flags = (
        ["rustc", "--edition=2021"]
        if host
        else FLAGS + ["-Clto", "-Clink-arg=--entry=probe"]
    )
    run(
        flags
        + [
            TOOLS / "services.rs",
            "--extern",
            f"tinkertoy_rs={HOST if host else ARM}",
            "-o",
            path,
        ],
        env=dict(os.environ, ROUTE_TYPES=str(desc.resolve())),
    )
    if host:
        r = subprocess.run([path.resolve()], capture_output=True)
        if negative:
            assert r.returncode and b"wrong owner" in r.stderr, r.stderr
        elif r.returncode:
            raise RuntimeError(r.stderr)


def measure(args):
    i, (wire, manual) = args
    route = Route.parse(wire)
    auto, strong = decision(infer, route), decision(handwritten, route)
    assert auto == strong == manual, (wire, auto, strong, manual)
    if manual == "reject":
        try:
            resolve(wire)
        except ValueError:
            return [wire, manual, strong, auto, "rejected", "", "", "", ""]
        raise AssertionError(wire)
    assert resolve(wire) == config(route, manual) == config(route, strong)
    stats = []
    for label, policy in [("manual", manual), ("auto", auto)]:
        path = BUILD / f"{i}-{label}.elf"
        if route.via == "svc":
            firmware(route, policy, path)
            mem = (*layout(path)[:2], "")
        else:
            sampler(route, policy, path)
            mem = sections(path)
        stats.append((*mem, hashlib.sha256(path.read_bytes()).hexdigest()))
    assert stats[0] == stats[1], (wire, stats)
    if route.via != "svc":
        sampler(route, auto, BUILD / f"{i}.exe", host=True)
        if auto == "local":
            conservative = BUILD / f"{i}-conservative.elf"
            sampler(route, "request", conservative)
            sampler(route, "request", BUILD / f"{i}-conservative.exe", host=True)
        if len(route.ends) > 1:
            sampler(route, "local", BUILD / f"{i}-bad.exe", host=True, negative=True)
    return [wire, manual, strong, auto, "identical", *stats[0]]


def edits(rows):
    # One catalogue change at a time, successful configurations only.
    for (x, p), (y, q) in combinations(rows, 2):
        a, b = Route.parse(x), Route.parse(y)
        if "reject" in (p, q) or (a.via == "svc") != (b.via == "svc"):
            continue
        diffs = [k for k in vars(a) if getattr(a, k) != getattr(b, k)]
        if len(diffs) == 1:
            yield x, y, diffs[0], 1 + int(p != q), 1, 1, int(p != q)


def qemu(rows):
    logs = []
    for variant in ["manual", "auto", "test"]:
        for idx in range(3):
            version = f"route-a-routing/{variant}{idx}"
            dest = Path("target") / version
            dest.mkdir(exist_ok=True)
            pair = []
            for i in (idx, idx + 3):
                wire, p = rows[i]
                route = Route.parse(wire)
                pair.append(wire)
                image = dest / (route.source + ".elf")
                if variant == "test":
                    firmware(route, infer(route), image, True)
                else:
                    image.write_bytes((BUILD / f"{i}-{variant}.elf").read_bytes())
            irrigation(version, route_test=variant == "test", strict=True)
            logs.append(
                [
                    variant,
                    *pair,
                    "pass",
                    "pass",
                    "pass",
                    "pass" if variant == "test" else "n/a",
                ]
            )
    table("qemu.csv", "build,actuator,monitor,dry,wet_ack,empty,svc", logs)


def changes(rows):
    # Change only the trusted component contract, deliberately freeze all site
    # selections and the name-based lookup. These are NOT measured developer errors.
    for name, catalogue, key, value, expected in [
        (
            "callback_added",
            CALLS,
            "actuator",
            {"post", "register"},
            {"actuator>svc>app": "replace"},
        ),
        (
            "revoke_exported",
            CALLS,
            "editor",
            {"register", "unregister"},
            {r + ">svc>app+editor": "full" for r in ("actuator", "monitor")},
        ),
        (
            "cookie_removed",
            SOURCES,
            "adc",
            (False, True, "Device"),
            {
                f"adc>{q}>{ends}": "drain" if ends == "a" else "reject"
                for q in ("shift", "ring")
                for ends in ("a", "a+b")
            },
        ),
        (
            "barrier_lost",
            SOURCES,
            "raw",
            (False, False, None),
            {f"raw>{q}>a": "reject" for q in ("shift", "ring")},
        ),
    ]:
        with patch.dict(catalogue, {key: value}):
            for wire, manual in rows:
                route = Route.parse(wire)
                desired = expected.get(wire, manual)
                actual = decision(infer, route)
                assert desired == actual, (name, wire)
                if actual != manual:
                    yield name, wire, manual, decision(handwritten, route), actual
    for invalid in (
        "unknown>svc>app",
        "timer>unknown>a",
        "raw>ring>a+a",
        "adc>ring>a+b+c",
    ):
        try:
            resolve(invalid)
        except ValueError:
            continue
        raise AssertionError(invalid)
    with patch.dict(CALLS, {"admin": {"unknown"}}):
        assert decision(infer, Route.parse("actuator>svc>app+admin")) == "reject"


def main():
    if not __debug__:
        raise RuntimeError("enable validation assertions")
    OUT.mkdir(parents=True, exist_ok=True)
    HOST.parent.mkdir(parents=True, exist_ok=True)
    with (TOOLS / "wires.csv").open(encoding="utf8") as f:
        rows = list(csv.reader(f))[1:]
    assert len(set(x for x, _ in rows)) == len(rows) == 22
    for flags, lib in [(FLAGS, ARM), (["rustc", "--edition=2021"], HOST)]:
        run(
            flags
            + [
                "--crate-name=tinkertoy_rs",
                "--crate-type=rlib",
                "src/lib.rs",
                "-o",
                lib,
            ]
        )
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(measure, enumerate(rows)))
    table(
        "policies.csv",
        "wire,manual,table,inferred,comparison,flash_B,static_B,object_B,sha256",
        results,
    )
    table(
        "uniform.csv",
        "wire,uniform_flash_B,uniform_static_B,uniform_object_B",
        [
            (wire, *sections(BUILD / f"{i}-conservative.elf"))
            for i, (wire, p) in enumerate(rows)
            if p == "local"
        ],
    )
    table(
        "edits.csv",
        "before,after,field,explicit,table,inferred,stale_if_unchanged",
        edits(rows),
    )
    table(
        "contracts.csv",
        "change,wire,explicit_frozen,table_frozen,inferred",
        changes(rows),
    )
    table(
        "rules.csv",
        "method,selector_sloc",
        [
            (
                fn.__name__,
                sum(
                    bool(s.strip()) and not s.lstrip().startswith("#")
                    for s in inspect.getsource(fn).splitlines()
                ),
            )
            for fn in (handwritten, infer)
        ],
    )
    bad = subprocess.run(
        FLAGS
        + [
            "platforms/arm/sensor.rs",
            "--cfg",
            "route_fixed",
            "--extern",
            f"tinkertoy_rs={ARM}",
            "-Clink-arg=-Tboard.ld",
            "-o",
            BUILD / "bad.elf",
        ],
        capture_output=True,
    )
    assert (
        bad.returncode and b"E0080" in bad.stderr and b"ROLE == ACTUATOR" in bad.stderr
    )
    qemu(rows)


if __name__ == "__main__":
    main()
