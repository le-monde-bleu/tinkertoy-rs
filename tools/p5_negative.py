"""Compile real downstream positive controls and check specific failure reasons."""

from pathlib import Path
import subprocess as sp
import tempfile

if not __debug__:
    raise SystemExit("assertions required")

event = """
use tt_execution::composition::*;
use tt_compact::{Counted,Scan,Arrival,Slots,Eager};
type Engine=Scan<Arrival,false>;
fn check<C:Controller<4>,D:Dispatcher<4>>() {}
pub fn test(){check::<Counted<Engine,Slots<4>>,Eager>();}
"""
release = """
use tt_memory::heap::StackPool;
use tt_compact::Bitmap;
pub fn test(data:&mut [u8]){
    let mut a=Bitmap::<64>::open(data).unwrap();
    let ticket=a.reserve().unwrap();
    let _=a.release(ticket);
}
"""
cases = [
    (
        "missing scheduler",
        event,
        "Counted<Engine",
        "Counted<()",
        "E0277",
        "Scheduler<4>",
    ),
    ("missing dispatcher", event, ",Eager>();", ",()>();", "E0277", "Dispatcher<4>"),
    ("registry capacity", event, "Slots<4>", "Slots<3>", "E0277", "Table<4>"),
    (
        "duplicate release",
        release,
        "let _=a.release(ticket);",
        "let _=a.release(ticket);let _=a.release(ticket);",
        "E0382",
        "moved value",
    ),
]
Path("target").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    deps = {
        "compact": "extensions/compact",
        "execution": "components/execution",
        "memory": "components/memory",
    }
    (root / "Cargo.toml").write_text(
        """[workspace]
[package]
name="downstream-check"
version="0.0.1"
edition="2021"
[lib]
path="lib.rs"
[dependencies]
"""
        + "".join(f'tt-{k}={{path="../../{v}"}}\n' for k, v in deps.items())
    )
    for name, source, needle, bad, code, reason in cases:
        assert source.count(needle) == 1
        for invalid in (False, True):
            (root / "lib.rs").write_text(
                source.replace(needle, bad) if invalid else source
            )
            p = sp.run(
                ["cargo", "check", "--quiet", "--offline"], cwd=root, stderr=sp.PIPE
            )
            msg = p.stderr.decode("utf8", "replace")
            if invalid:
                assert p.returncode and f"error[{code}]" in msg and reason in msg, msg
            else:
                assert not p.returncode, msg
        print("PASS", name, "valid compiled, invalid rejected", code)
