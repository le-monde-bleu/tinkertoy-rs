"""Compile a downstream consumer against only the public control API."""

from pathlib import Path as P
import subprocess as sp, json, shutil

assert __debug__
d = P("target/privacy26")
d.mkdir(exist_ok=True)
probe = P("tools/n26/probe")
(d / "Cargo.toml").write_text(
    (probe / "Cargo.toml").read_text().replace("../../..", "../..")
    + '\n[[bin]]\nname="trial"\npath="main.rs"\n'
)
shutil.copyfile(probe / "Cargo.lock", d / "Cargo.lock")
rows = {}
for name, body, code in [
    ("owned", "assert!(s.command(1,1,0));let _=s.try_consume(1,Some);", None),
    ("submit", "let _=s.submit();", "E0599"),
    ("private", "let _=&mut s.slots;", "E0616"),
    ("borrow", "let _=s.try_consume(1,|v| Some(&v));", "E0515"),
]:
    (d / "main.rs").write_text(
        "#![forbid(unsafe_code)]\nuse control::{ClosedSession,Session};\nfn main(){let mut s=ClosedSession::<2>::default();"
        + body
        + "}\n"
    )
    p = sp.run(
        ["cargo", "check", "--bin", "trial", "--frozen", "--message-format=json"],
        cwd=d,
        capture_output=True,
        text=True,
    )
    errors = [
        j["message"]
        for j in map(json.loads, p.stdout.splitlines())
        if j["reason"] == "compiler-message"
        and j["message"]["level"] == "error"
        and j["message"]["code"]
    ]
    assert p.returncode == (101 if code else 0) and [
        m["code"]["code"] for m in errors
    ] == ([code] if code else []), (errors, p.stderr)
    rows[name] = [p.returncode, code, [m["message"] for m in errors]]
P("results/open-assembly/n26/privacy.json").write_text(
    json.dumps(rows, indent=2) + "\n", newline="\n"
)
