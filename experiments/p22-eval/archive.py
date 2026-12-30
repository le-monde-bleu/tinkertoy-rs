"""Save the effective build inputs, not object files or SDKs."""

from pathlib import Path as P
import hashlib, json, sys, subprocess as sp, re

w = P(sys.argv[1]).resolve()
out = w / "out"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def loc(p):
    s = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf8"), flags=re.S)
    return sum(bool(line.split("//")[0].strip()) for line in s.splitlines())


def version(*cmd):
    return sp.check_output(cmd, encoding="utf8").splitlines()[0]


def record(p):
    return dict(hash=sha(p), lines=loc(p))


z = w / "target/rtos/z-monitor/zephyr/.config"
cfg = [
    s
    for s in z.read_text().splitlines()
    if s.startswith(
        (
            "CONFIG_MAIN_STACK_SIZE=",
            "CONFIG_ISR_STACK_SIZE=",
            "CONFIG_SYS_CLOCK_TICKS_PER_SEC=",
            "CONFIG_SIZE_OPTIMIZATIONS=",
            "CONFIG_IDLE_STACK_SIZE=",
            "CONFIG_SRAM_SIZE=",
        )
    )
]
art = dict(
    node=version("node", "--version"),
    miri=version("cargo", "+nightly-2025-02-01", "miri", "--version"),
    python=sys.version.split()[0],
    zephyr_config=cfg,
)
art["rtos"] = {p.name: record(p) for p in sorted((w / "rtos").glob("*")) if p.is_file()}
art["apps"] = {
    n: record(w / "apps" / n / "src/lib.rs") for n in ("gateway", "actuator", "monitor")
}
art["rust_sources"] = {}
for folder in ("foundation", "modules", "composition", "apps", "systems"):
    files = sorted(
        p
        for p in (w / folder).rglob("*")
        if p.suffix in (".rs", ".s") and "tests" not in p.parts and p.name != "link.rs"
    )
    art["rust_sources"][folder] = {
        p.relative_to(w).as_posix(): record(p) for p in files
    }
art["firmware"] = {
    p.name: sha(p)
    for p in [
        w / "word.elf",
        *(
            w / "target/thumbv7m-none-eabi/release" / n
            for n in ("monitor", "actuator", "gateway")
        ),
    ]
}
art["script_hashes"] = {
    p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    for p in [
        *sorted(P("experiments/p22-eval").glob("*.py")),
        *(
            P("experiments") / p
            for p in "compare/build.py compare/ports.rs compare/layout.py compare/measurements.py compare/loop.py compare/verify.py compare/source.py p1011/audit.py p10/trace.py p10/cpp.py phase1/perf.py phase1/run.py tools/active_report.py tools/cpp.py tools/rtos_build.py tools/rtos_sources.py tools/rtos_water.py tools/measure.py tools/board.py".split()
        ),
    ]
}
(out / "sources.json").write_text(
    json.dumps(art, indent=2) + "\n", encoding="utf8", newline="\n"
)
