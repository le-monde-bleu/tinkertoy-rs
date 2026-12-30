"""Run from workspace root with python -B experiments/p12/host.py."""

from pathlib import Path
import subprocess as sp
import tempfile
import sys, os

os.environ["CARGO_INCREMENTAL"] = "0"

if not __debug__:
    raise SystemExit("enable assertions")
out = Path("experiments/p12/results")
out.mkdir(exist_ok=True, parents=True)
with tempfile.TemporaryDirectory(dir=Path.home(), prefix="tt-p12-") as tmp:
    lib = Path(tmp) / "libtt_modules.rlib"
    rust = ["rustc", "--edition=2021", "--crate-type=lib", "--out-dir", tmp]
    sp.run(rust + ["--crate-name", "tt_modules", "modules/src/lib.rs"], check=True)
    pre = """#![forbid(unsafe_code)]
use tt_modules::services::pool::*;
enum A {}
enum B {}
fn main() {
let p=Pool::<A,1,1>::new();
let q=Pool::<B,1,1>::new();
let mut r=p.attach(0).unwrap();
let mut s=q.attach(0).unwrap();
let t=r.request().unwrap();
let mut w=p.grant(0,t.sequence()).unwrap();
w.push(1);
"""
    rows = []
    for code, body in [
        (
            "pass",
            "let a=t; let x=w; assert!(x.publish().is_ok()); assert_eq!(r.take(a),Some([1])); let u=s.request().unwrap(); s.take(u);",
        ),
        ("E0382", "w.publish(); w.publish();"),
        ("E0277", "fn copy<T:Copy>(_:T){} copy(w);"),
        ("E0599", "w.clone();"),
        ("E0451", "let _=Writer{ticket:t,used:0};"),
        ("E0423", "let _=Ticket(t.0,0);"),
        ("E0308", "s.take(t);"),
        ("E0382", "let x=r; r.take(t);"),
        ("E0277", "fn copy<T:Copy>(_:T){} copy(r);"),
    ]:
        a = sp.run(
            rust + ["--extern", f"tt_modules={lib}", "-"],
            input=(pre + body + "}").encode(),
            capture_output=True,
        )
        err = a.stderr.decode()
        assert (
            a.returncode == 0
            if code == "pass"
            else a.returncode and f"error[{code}]" in err
        ), err
        rows.append([code, body])
    import json

    (out / "downstream.json").write_text(
        json.dumps(rows, indent=2) + "\n", newline="\n"
    )
    for mode in sys.argv[1:] or ["host", "miri"]:
        cmd = ["cargo"] + (["+nightly-2025-02-01", "miri"] if mode == "miri" else [])
        cmd += [
            "test",
            "--frozen",
            "--target-dir",
            tmp,
            "-p",
            "tt-irrigation",
            "-p",
            "tt-modules",
            "--lib",
            "--test",
            "batch",
        ]
        res = sp.check_output(cmd, text=True)
        print(res)
        (out / (mode + ".txt")).write_text(res.strip() + "\n", newline="\n")
