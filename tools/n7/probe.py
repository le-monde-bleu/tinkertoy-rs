"""Test-only workspace beside the exported collection. No package sources edited."""

from pathlib import Path as P
import subprocess, sys, shutil, json

assert __debug__
root = P(sys.argv[1]).resolve()
d = root / "checks"
d.mkdir(exist_ok=True)
(d / "Cargo.toml").write_text(
    """[workspace]
[package]
name="field-check"
edition="2021"
version="0.0.0"
[lib]
path="lib.rs"
[features]
full=[]
[dependencies]
tinkertoy-rs={path="../kit",features=["contracts"]}
meter-app={path="../meter/provider"}
"""
)
shutil.copyfile("tools/n7/faults.rs", d / "lib.rs")


def run(*args, error=None):
    r = subprocess.run(["cargo", *args], cwd=d, capture_output=True, text=True)
    if error:
        assert r.returncode and error in r.stderr, r.stderr
        return error
    assert not r.returncode, r.stderr
    return [l for l in r.stdout.splitlines() if l.startswith("test ")]


run("generate-lockfile", "--offline")
logs = {"guards": run("test", "--frozen", "--features", "full", "--lib")}
assert "5 passed" in logs["guards"][-1]
for name, source, reason in [
    (
        "ticket",
        "use tinkertoy_rs::identity::Ticket; fn forge()->Ticket{Ticket{domain:0,serial:1.try_into().unwrap()}}",
        "E0451",
    ),
    (
        "sealed",
        "fn require<T:tinkertoy_rs::transfer::Transport<u8>>(){} fn test(){require::<meter_app::Duo<u8>>()}",
        "E0277",
    ),
]:
    (d / "lib.rs").write_text(source)
    logs[name] = run("check", "--frozen", error=reason)
shutil.copyfile("tools/n7/faults.rs", d / "lib.rs")
print(logs)
P("target/n7/probes.json").write_text(json.dumps(logs, indent=2))
