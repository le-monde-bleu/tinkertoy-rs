"""Identify the six-task, eight-row table via the release LLVM IR, without changing flags in the measured images."""

from ablate import P, sp, lab, out, lib, entry, sources, digest
import json, re

assert __debug__
project = lab / "examples/n17/station"
report = {}
for k, body, start in sources():
    if k not in ("00", "11"):
        continue
    for path, text in ((lib, body), (entry, start)):
        (lab / path).write_text(text, newline="\n")
    sp.run(
        [
            "cargo",
            "rustc",
            "--frozen",
            "--release",
            "--target",
            "thumbv7m-none-eabi",
            "--bin",
            "station",
            "--",
            "--emit=llvm-ir",
        ],
        cwd=project,
        check=True,
    )
    f = max(
        (project / "target/thumbv7m-none-eabi/release/deps").glob("station-*.ll"),
        key=lambda p: p.stat().st_mtime_ns,
    )
    s = f.read_text()
    (name,) = [
        l for l in s.splitlines() if l.startswith("define ") and "route_value" in l
    ]
    code = s.split(name)[1].split("\n}")[0]
    tables = {}
    for line in s.splitlines():
        var = line.split(" ", 1)[0]
        if line.startswith("@alloc_") and var in code and "constant <{" in line:
            layout = line.split("constant <{")[1].split("}>")[0]
            if "ptr" in layout:
                continue
            size = sum(map(int, re.findall(r"\[(\d+) x i8\]", layout)))
            if size > 24:
                tables[var] = dict(
                    bytes=size,
                    initializer=line,
                    uses=[l for l in code.splitlines() if var in l],
                )
    report[k] = dict(
        ir=digest(f.read_bytes()),
        sources=[digest(x.encode()) for x in (body, start)],
        tables=tables,
    )
    print(k, [t["bytes"] for t in tables.values()], flush=True)
(out / "layout.json").write_text(
    json.dumps(report, indent=2, sort_keys=True) + "\n", newline="\n"
)
