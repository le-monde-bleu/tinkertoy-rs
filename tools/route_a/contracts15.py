"""Distinguish rejected assemblies from behavioral counterexamples."""

from modules15 import HOST, SRC, OUT, build
from pathlib import Path
import csv, subprocess as sp, tempfile

cases = [
    (
        "no_tick",
        "use tinkertoy_rs::scheduler::assembly::{Handle,Tick}; fn needs<T:Handle<Tick>>(){} needs::<scan::Scan>();",
    ),
    (
        "untrusted_transport",
        "use tinkertoy_rs::transfer::Transport; fn needs<T:Transport<()>>(){} needs::<fifo::Circular<(),2>>();",
    ),
    (
        "wrong_pool",
        "use tinkertoy_rs::modules::Pool; fn needs<T:Pool>(){} needs::<table::Sparse>();",
    ),
    (
        "wrong_dimensions",
        "use tinkertoy_rs::{modules::Scheduler,scheduler::Multi}; fn needs<T:Scheduler>(){} needs::<Multi<3,4,true>>();",
    ),
]
with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    flags = build(HOST, root / "build")
    for lib in ["scan", "fifo", "table"]:
        flags += ["--extern", f"{lib}={root/'build'/('lib'+lib+'.rlib')}"]
    rows = []
    for name, code in cases:
        p = root / (name + ".rs")
        p.write_text("fn main(){" + code + "}")
        r = sp.run(
            flags + [p, "--emit=metadata", "--out-dir", root], capture_output=True
        )
        assert r.returncode and b"error[E0277]" in r.stderr, r.stderr
        rows.append([name, "compile", "E0277"])
    exe = root / "bad.exe"
    sp.run(flags + [SRC / "counterexample.rs", "-o", exe], check=True)
    rows.append(["lifo", "runtime", sp.check_output([exe], text=True).strip()])
    assert rows[-1][-1] == "10 20 -> 20 10"
    with (OUT / "contracts15.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["case", "stage", "observed"])
        w.writerows(rows)
    print(rows)
