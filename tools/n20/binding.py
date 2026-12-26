"""Check a changed foundation file against the existing policy approval in a disposable kit."""

import json, sys, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "tools/n10")
import external as ext

assert __debug__
a = sys.argv[1]
target = ext.targets[a]
root = P("target/n14") / ("kit-" + a)
assert (P("target/n14") / ("drift" + a + ".exit")).read_text().strip() == "0"
p = root / "examples/n14/level"
env = ext.env | {
    "CARGO_HOME": str((root / "target/cargo-home").resolve()),
    "CARGO_TARGET_DIR": str((root / "target/build").resolve()),
}


def check(mode, classification):
    proc = sp.run(
        [
            ext.rust / "cargo.exe",
            "build",
            "--frozen",
            "--release",
            "--target",
            target,
            "--message-format=json-render-diagnostics",
            "--features",
            mode,
        ],
        cwd=p,
        env=env,
        text=True,
        errors="replace",
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
    )
    if mode == "manual":
        assert (
            proc.returncode == 101 and "manual omission lacks proof" in proc.stdout
        ), proc.stdout[-800:]
        return {"exit": 101, "diagnostic": "manual omission lacks proof"}
    assert proc.returncode == 0, proc.stdout[-800:]
    rows = [json.loads(s) for s in proc.stdout.splitlines() if s.startswith("{")]
    (report,) = [
        P(row["out_dir"]) / "decision.txt"
        for row in rows
        if row.get("reason") == "build-script-executed"
        and (P(row["out_dir"]) / "decision.txt").exists()
    ]
    decision = report.read_text()
    assert "ready=" + classification in decision
    assert (
        "CheckedReady" in report.with_name("binding.rs").read_text()
    ) == classification.startswith("keep")
    return decision


file = root / "assembly" / (a + ".rs")
prior = file.read_bytes()
assert prior == (P("assembly") / file.name).read_bytes()
clean = check("auto", "omit:reviewed")
try:
    file.write_bytes(prior + b"\n// test-only change to the machine backend\n")
    retained = check("auto", "keep:unmatched")
    denied = check("manual", "")
finally:
    file.write_bytes(prior)
restored = check("auto", "omit:reviewed")
assert clean == restored and retained.split()[1] != clean.split()[1]
(P("target") / ("bind20" + a + ".json")).write_text(
    json.dumps(
        dict(clean=clean, changed=retained, manual=denied, restored=restored), indent=2
    )
    + "\n",
    newline="\n",
)
print("PASS", a, "foundation change, manual refusal, restoration")
