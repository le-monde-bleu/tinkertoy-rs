"""Stage frozen inputs. Reuse the historical ports with P10.13 application logic."""

import json, sys, shutil, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

w = P(sys.argv[1]).resolve()
r.pin = "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
out = w / "out"
cache = r.cpp.parent / "rtos"
gcc = next(r.cpp.parent.glob("xpack-arm-*/bin/arm-none-eabi-gcc.exe"))
env = dict(r.env, P9_ONLY="arm,p9,cpp,gateway,monitor,actuator")


def call(*args, cwd=w):
    sp.run([sys.executable, "-B", *args], cwd=cwd, check=True, env=env)


if "base" in sys.argv:
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "experiments/tools",
            "experiments/rtos",
            "experiments/phase1",
            "experiments/p10",
        ],
        check=True,
    )
    r.prepare(w)
    # The frozen driver expects rtos/ relative to its temporary build root.
    shutil.copytree("experiments/rtos", w / "rtos")
    call("experiments/p10/cpp.py", w, cwd=P.cwd())
    rows = json.loads(
        sp.check_output(["node", "experiments/p9/check.mjs", r.deps], cwd=w, env=env)
    )
    assert len(rows["results"]) == 6
    r.write(out / "p9.json", rows)
if "ports" in sys.argv:
    d = w / "target/rtos"
    d.mkdir(parents=True, exist_ok=True)
    for name in ["freertos", "zephyr", "cmsis"]:
        shutil.copyfile(cache / (name + ".tgz"), d / (name + ".tgz"))
    call(P("experiments/tools/rtos_sources.py").resolve())

    def source(p):
        return P(p).read_text(encoding="utf8")

    driver = source("experiments/tools/rtos_build.py")
    driver = (
        driver[: driver.index("gcc =")]
        + "gcc = Path("
        + repr(str(gcc))
        + ")\n"
        + driver[driver.index("def run") :]
    )
    driver = driver[: driver.index("lib = root")] + driver[driver.index("def free") :]
    driver = (
        driver[: driver.index('        "--extern"')]
        + driver[driver.index('        "rtos/tasks.rs"') :]
    )
    driver = driver.replace(
        '(root / "python").absolute()', "Path(" + repr(str(cache / "python")) + ")"
    )
    (w / "build.py").write_text(driver, encoding="utf8")
    ports = source("experiments/compare/ports.rs")
    if (w / "rtos/protocol.rs").exists():
        ports = ports.replace("../systems/irrigation/src/protocol.rs", "protocol.rs")
    tasks = source("experiments/rtos/tasks.rs").replace(
        "use tinkertoy_rs::wire::*;", ports
    )
    tasks = (
        tasks[: tasks.index("            let w =")]
        + "            monitor::read(&mut Port, watch());\n"
        + tasks[tasks.index("            continue;") :]
    )
    tasks = (
        tasks[: tasks.index("            FLAG.store")]
        + """            monitor::notify(&mut Port, if id==2 {Watch::ForDry} else {Watch::ForWet})
        } else if cfg!(actuator) {
            match id {
                1 => actuator::open(&mut Port),
                2 => actuator::alert(&mut Port),
                3 => actuator::close(&mut Port),
                _ => {}
            }
"""
        + tasks[tasks.index("        } else {\n            let buf") :]
    )
    (w / "rtos/tasks.rs").write_text(tasks, encoding="utf8")
    call("build.py")
    r.write(
        out / "ports.json",
        {
            str(p.relative_to(w)): r.sha(p)
            for p in [
                w / "rtos/tasks.rs",
                *d.glob("*.tgz"),
                *d.glob("z-*/zephyr/.config"),
            ]
        },
    )
