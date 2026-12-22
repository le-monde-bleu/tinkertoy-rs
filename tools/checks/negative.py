"""Compile both valid controls and deliberately invalid clients. No firmware runs."""

import sys, subprocess as sp, tempfile, json
from pathlib import Path

sys.path.insert(0, "tools")
from workspace import library

prefix = """
use tinkertoy_rs::{
    controller::Controller, events::Registry, heap::Heap, runtime::Workers,
    memory::{Allocator, Constant, Exact, FreeList, Fixed},
    scheduler::{Multi, Fresh, RoundRobin, assembly::Fifo}
};
type Tasks = Controller<FreeList<2>,Exact,2,2,true>;
fn tasks() -> Tasks {Controller::new(Allocator::new(FreeList::new(128)),1)}
"""
prefix += '#[path = "platforms/irq.rs"] mod irq;\n'
cases = [
    (
        "IRQ collision",
        "let _=irq::decode::<11,15,22>(22);",
        "let _=irq::decode::<11,15,15>(15);",
        "E0080",
    ),
    ("events", "Registry::<4>::new([1;4]);", "Registry::<0>::new([]);", "E0080"),
    ("levels", "Multi::<2,2,true>::new(1);", "Multi::<2,0,true>::new(1);", "E0080"),
    (
        "task capacity",
        "let _:Tasks=tasks();",
        "Controller::<FreeList<2>,Exact,257,2,true>::new(Allocator::new(FreeList::new(128)),1);",
        "E0080",
    ),
    (
        "priority",
        "let _=tasks().create_at::<1>(64, |_|None);",
        "let _=tasks().create_at::<2>(64, |_|None);",
        "E0080",
    ),
    ("pool", "Fixed::<8>::new(4);", "Fixed::<0>::new(4);", "E0080"),
    (
        "alignment",
        "let _=Heap::<Constant<8>>::new(&mut [0;80]).unwrap().allocate_fixed::<8>();",
        "let _=Heap::<Constant<8>>::new(&mut [0;80]).unwrap().allocate_fixed::<7>();",
        "E0080",
    ),
    (
        "fresh",
        "let _=Multi::<2,2,true,RoundRobin,Fifo<2>>::fresh(1,RoundRobin,Fifo::default());",
        "let _=Fresh(Multi::<2,2,true>::new(1));",
        "E0423",
    ),
    (
        "receiver",
        "fn f(w:&mut Workers){let r=w.receiver().unwrap();let _=r.destination();let _=w.block(1,1);}",
        "fn f(w:&mut Workers){let r=w.receiver().unwrap();let _=w.block(1,1);let _=r.destination();}",
        "E0499",
    ),
]
with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    cmd = ["rustc", "--edition=2021", "--cap-lints", "allow", *library([])]
    for name, valid, invalid, expected in cases:
        for source, code in ((valid, None), (invalid, expected)):
            result = sp.run(
                cmd
                + [
                    "--emit=llvm-ir",
                    "--error-format=json",
                    "-o",
                    root / "case.ll",
                    "-",
                ],
                input=prefix + "fn main(){" + source + "}",
                text=True,
                capture_output=True,
                encoding="utf-8",
            )
            errors = [
                e["code"]["code"]
                for line in result.stderr.splitlines()
                if (e := json.loads(line)).get("code")
            ]
            assert (
                result.returncode == 0
                if not code
                else result.returncode != 0 and code in errors
            ), (name, result.stderr[:800])
        print(name, "valid compiled, invalid rejected", expected)
