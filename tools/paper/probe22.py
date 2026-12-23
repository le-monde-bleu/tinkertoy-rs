"""Compile unchanged endpoints together. Probe type and event semantics, not a merged image."""
from pathlib import Path
import json
import subprocess as sp
import sys
import tempfile

from replay22 import extract

CODE = """#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::{Id, modules::Scheduler};
use tt_urgent::Urgent;
use tinkertoy_rs::{app::Sampler, modules::Slots, runtime::{Id as Rid, Sensor}};

pub fn exercise() {
    let value = demo_sampler::App.sample(&mut Slots::default(), 0, 1, 80);
    assert_eq!(tt_temperature::sample(40, u32::from(value)), Some(80));
    assert!(tt_temperature::overheated(u32::from(value)));
    let mut u = Urgent::default();
    let mut s = Sensor::new();
    assert_eq!(u.post(Id(1), 16), Ok(Some(Id(1))));
    assert_eq!(s.post(Rid(1), 16), Ok(Some(Rid(1))));
    assert_eq!(u.post(Id(3), 32), Ok(None));
    assert_eq!(s.post(Rid(3), 32), Ok(Some(Rid(3))));
    assert_eq!(u.complete(), Some((16, Some(Id(3)))));
    assert_eq!(s.complete(), Some((32, None)));
    assert_eq!(u.complete(), Some((16, None)));
    assert_eq!(s.complete(), Some((16, None)));
}

#[test]
fn compare() { exercise(); }
"""
NEGATIVE = {
    "different_id": ("E0308", "pub fn bad(x: Id) -> Rid { x }"),
    "event_vs_task": ("E0277", "pub fn bad() { fn need<T: tinkertoy_rs::modules::Scheduler>() {} need::<Urgent>(); }"),
    "exclusive_loan": ("E0499", """pub fn bad() {
        use tinkertoy_rs::transfer::{Channel, OneShot};
        let mut b = [0u8];
        let mut a = Channel::<OneShot>::new(&mut b).unwrap();
        let _other = Channel::<OneShot>::new(&mut b).unwrap();
        let _ = a.submit();
    }"""),
}


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    Path("target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        base = Path(tmp).resolve()
        for name in ("r21", "p7"):
            extract(name, base / name)
        client = base / "client"
        client.mkdir()
        (client / "Cargo.toml").write_text("""[workspace]
[package]
name = "r22-probe"
version = "0.1.0"
edition = "2021"
[dependencies]
tinkertoy-rs = { path = "../r21" }
demo-sampler = { path = "../r21/apps/sampler" }
tt-interfaces = { path = "../p7/interfaces" }
tt-temperature = { path = "../p7/extensions/developer/temperature" }
tt-urgent = { path = "../p7/extensions/developer/urgent" }
""")
        (client / "src").mkdir()
        src = client / "src/lib.rs"
        src.write_text(CODE)
        sp.run(["cargo", "test", "--offline", "--quiet"], cwd=client, check=True)
        print("PASS host: sample 80, urgent queues 3, sensor preempts 1, both restore parent", flush=True)
        for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
            sp.run(["cargo", "check", "--quiet", "--offline", "--locked", "--target", target],
                   cwd=client, check=True)
            print("PASS type check", target, flush=True)
        for case, (code, body) in NEGATIVE.items():
            src.write_text(CODE + body)
            test = sp.run(["cargo", "check", "--offline", "--locked", "--message-format=json"],
                          cwd=client, stdout=sp.PIPE)
            errors = [msg["message"]["code"]["code"] for msg in map(json.loads, test.stdout.splitlines())
                      if msg["reason"] == "compiler-message" and msg["message"]["level"] == "error"
                      and msg["message"]["code"]]
            assert test.returncode and errors == [code], (case, errors)
            print("PASS reject", case, code)
        sdk = base / "r21"
        sp.run([sys.executable, "sdk/compose.py", "check", "apps/sampler"], cwd=sdk, check=True)
        bad = sdk / "apps/sampler/system.toml"
        bad.write_text('role = "thermal"\n')
        result = sp.run([sys.executable, "sdk/compose.py", "check", "apps/sampler"],
                        cwd=sdk, stderr=sp.PIPE)
        assert result.returncode and b"role: choose" in result.stderr, result.stderr
        print("PASS reject unknown role thermal")


if __name__ == "__main__":
    main()
