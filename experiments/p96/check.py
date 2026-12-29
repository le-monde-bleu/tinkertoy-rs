"""Compile isolated consumers. The kernel and its build have no Python dependency."""

import io
import json
import subprocess as sp
import tarfile
import tempfile
from pathlib import Path

BASE = "497a31d0aebfdb0cbd1c8d1ead7d30b7ff2a2178"
ARM = "thumbv7m-none-eabi"
PC = "i686-unknown-linux-gnu"


def boot(slots, depth=0, worker=False, deferred=False, old=False, size=512):
    entry = (
        ("fn worker(_: Device)->! {loop{}}" if old else "const WORKER: Option<Handler> = Some(worker);")
        if worker
        else ""
    )
    return f"""
use tt_startup::*;
extern "C" fn worker()->! {{loop{{}}}}
struct Driver;
const N:usize = {slots};
impl Config<N> for Driver {{
    const STACKS:[usize;N]=[{size};N];
    const DEPTH:usize={depth};
    const DEFER_WORKERS:bool={str(deferred).lower()};
    const TIMER:bool=false;
    const RX:bool=false;
}}
impl Startup<N> for Driver {{
    type State=Self;
    fn boot()->Self {{Self}}
    fn main(_:Device)->! {{loop{{}}}}
    {entry}
}}
impl Policy for Driver {{
    fn handle(&mut self,c:Context,_:Trap,_:u32)->Action {{Action::Run(c.current,0)}}
}}
tt_startup::install!(crate::Driver{',crate::N' if old else ''});
"""


unused = """
use tt_composition::*;
use tt_modules::services::Loopback;
struct R;
impl Recipe for R {
    const TABLE:Table=Table::new(&[Binding::new::<Loopback>(16),Binding::new::<Loopback>(16)]);
}
pub fn build() { let _ = Client::<R,_>::new(|_,_| 0); }
"""
alignment = """
use tt_modules::memory::*;
pub fn request(n:usize)->Option<usize>{Constant::<0>::size(n)}
"""


def cases(old):
    # Same invalid systems on each side, adjusted only for entry syntax.
    for key, src, hint in [
        ("no_worker", boot(2, old=old), "missing worker entry"),
        ("deferred_no_worker", boot(2, deferred=True, old=old), "missing worker entry"),
        ("mixed_frames", boot(2, 1, True, old=old), "nested frames require one slot"),
        ("unused_duplicate", unused, "duplicate service"),
        ("zero_alignment", alignment, "zero alignment"),
    ]:
        yield key, src, None if old else ("E0080", hint)
    yield "single", boot(1, 2, old=old), None
    yield "multi", boot(3, worker=True, old=old), None
    yield "deferred", boot(2, worker=True, deferred=True, old=old), None
    if old:
        return
    # Change one input of an actual system, in memory only.
    pair = Path("systems/smoke/src/p7.rs").read_text(encoding="utf8")
    readers = Path("systems/irrigation/src/lib.rs").read_text(encoding="utf8")
    yield "mismatched_pair", pair.replace("SLOTS: usize = 2;", "SLOTS: usize = 3;"), (
        "E0599",
        "Schedule<2, 1, true>",
    )
    yield "empty_gateway", readers.replace("READERS: usize = 3;", "READERS: usize = 0;"), (
        "E0080",
        "gateway needs a reader",
    )
    yield "explicit_slots", boot(2, worker=True).replace(
        "install!(crate::Driver)", "install!(crate::Driver,2)"
    ), None
    yield "wrong_count", boot(2, worker=True).replace(
        "install!(crate::Driver)", "install!(crate::Driver,3)"
    ), ("E0277", "Startup<3>")
    yield "bad_stack", boot(1, size=513), ("E0080", "invalid stack geometry")
    yield "zero_slots", boot(0), ("E0080", "N > 0")
    yield "overflow", "const _:tt_startup::Layout<65536> = tt_startup::Layout::new([65536;65536]);", (
        "E0080",
        "stack layout overflow",
    )
    yield "event_depth_zero", "use tt_modules::execution::*;pub fn f(){let _ = Events::<_,0,1,true>::new(Registry([None;2]));}", (
        "E0080",
        "D > 0",
    )
    yield "bad_entry", boot(2, worker=True).replace('extern "C" fn worker()', "fn worker()"), (
        "E0308",
        "mismatched types",
    )
    yield "pool_tail", "use tt_modules::memory::*;const _: Fast<8,2> = Fast::new(33);", None
    yield "short_bitmap", "use tt_modules::memory::*;const _: Fast<8> = Fast::new(33);", (
        "E0080",
        "pool bitmap too small",
    )
    yield "pool_overflow", "use tt_modules::memory::*;const _: Fixed<0x80000000> = Fixed::new(2);", (
        "E0080",
        "pool capacity overflow",
    )
    yield "duplicate_id", "tt_composition::service_ids!{enum Op{A=16,B=16}}", (
        "E0081",
        "discriminant value",
    )
    yield "reserved_id", "tt_composition::service_ids!{enum Op{A=15}}", ("E0080", "reserved service")
    yield "unhandled", "tt_composition::service_ids!{pub enum Op{A=16,B=17}} pub fn run(op:Op){match op{Op::A=>()}}", (
        "E0004",
        "Op::B",
    )
    yield "missing_call", """
use tt_composition::*;
use tt_modules::services::Call;
struct R;
impl Recipe for R { const TABLE:Table=Table::new(&[]); }
pub fn run(){Call::<16>::call(&mut Client::<R,_>::new(|_,_|0),0);}
""", (
        "E0080",
        "missing required service",
    )


def run(root, out, old, target):
    out.mkdir()
    args = [
        "rustc",
        "-Ldependency=.",
        "--edition=2021",
        "--target",
        target,
        "--crate-type=rlib",
        "-Cpanic=abort",
        "--cfg",
        "tt_board_arm" if target == ARM else "tt_board_ia32",
    ]
    for name, src in [
        ("tt_startup", "foundation/common/lib.rs"),
        ("tt_modules", "modules/src/lib.rs"),
        ("tt_composition", "composition/src/lib.rs"),
    ]:
        sp.run(args + ["--crate-name", name, str(root / src)], cwd=out, check=True)
        args += ["--extern", f"{name}=lib{name}.rlib"]
    if not old and target == ARM:
        sp.run(
            args + ["--crate-name", "irrigation_protocol", str(root / "apps/protocol/src/lib.rs")],
            cwd=out,
            check=True,
        )
        args += ["--extern", "irrigation_protocol=libirrigation_protocol.rlib"]
    report = {}
    for key, body, expected in cases(old):
        if target == PC and key not in (
            "single",
            "multi",
            "no_worker",
            "mixed_frames",
            "overflow",
            "pool_overflow",
        ):
            continue
        r = sp.run(
            args + ["--crate-name", "probe", "-"],
            input="#![no_std]\n#![forbid(unsafe_code)]\n" + body,
            cwd=out,
            text=True,
            capture_output=True,
        )
        if expected is None:
            ok = r.returncode == 0
        else:
            code, hint = expected
            ok = r.returncode != 0 and f"error[{code}]" in r.stderr and hint in r.stderr
        if not ok:
            raise RuntimeError((target, old, key, expected, r.stderr))
        report[key] = expected or "compiled"
    return report


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="tt-p96-") as name:
        tmp = Path(name)
        raw = sp.check_output(["git", "archive", BASE, "foundation", "modules/src", "composition/src"])
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            for m in archive:
                if m.isfile() and m.name.endswith((".s", ".rs")):
                    path = tmp / m.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.extractfile(m).read())
        print(
            json.dumps(
                {
                    target: {
                        label: run(tmp if old else Path.cwd(), tmp / (target + label), old, target)
                        for old, label in [(True, "p95"), (False, "p96")]
                    }
                    for target in [ARM, PC]
                },
                indent=2,
            )
        )
