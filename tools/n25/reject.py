"""Check compile-time boundaries with positive and negative Rust clients."""

import json, subprocess as sp, shutil
from pathlib import Path as P

assert __debug__
d = P("target/reject25")
d.mkdir(parents=True, exist_ok=True)
src = P("tools/n25/probe")
(d / "Cargo.toml").write_text(
    (src / "Cargo.toml").read_text().replace("../../..", "../..")
    + '\n[[bin]]\nname="trial"\npath="main.rs"\n'
)
shutil.copyfile(src / "Cargo.lock", d / "Cargo.lock")
report = {}
for name, expr, reason in [
    (
        "owned",
        "let mut storage=();let mut s=<InlineStage as Stage<Dynamic>>::bind(&mut storage);assert_eq!(s.process(7),7);",
        "",
    ),
    (
        "writer",
        "let mut bytes=[0u8;1];let _=<InlineStage as Stage<Dynamic>>::bind(&mut bytes);",
        "E0308",
    ),
    (
        "async",
        "let mut storage=();let mut s=<InlineStage as Stage<Dynamic>>::bind(&mut storage);s.signal();",
        "E0599",
    ),
    (
        "deferred",
        "let mut storage=();let mut s=<InlineStage as Stage<Dynamic>>::bind(&mut storage);s.process(|_| 7u8);",
        "E0308",
    ),
]:
    (d / "main.rs").write_text(
        "#![forbid(unsafe_code)]\nuse tinkertoy_rs::modules::*;\nfn main(){"
        + expr
        + "}\n"
    )
    p = sp.run(
        ["cargo", "check", "--bin", "trial", "--frozen", "--message-format=json"],
        cwd=d,
        capture_output=True,
        text=True,
    )
    errors = [
        m["message"]
        for m in map(json.loads, p.stdout.splitlines())
        if m["reason"] == "compiler-message" and m["message"]["level"] == "error"
    ]
    assert p.returncode == (101 if reason else 0), p.stderr
    errors = [m for m in errors if not m["message"].startswith("aborting due to")]
    assert [m["code"]["code"] for m in errors] == ([reason] if reason else []), errors
    report[name] = [p.returncode, reason, [m["message"] for m in errors]]
P("results/open-assembly/n25/reject.json").write_text(
    json.dumps(report, indent=2) + "\n", newline="\n"
)
