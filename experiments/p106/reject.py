"""Compile small isolated consumers with the real target crates and no startup code."""

import json, subprocess as sp, tempfile
from pathlib import Path

source = """
#![no_std]
#![forbid(unsafe_code)]
use tt_composition::{typed::*,typed_routes,dispatch::Routine,Client};
struct System;
fn raw(_: &mut (), r:tt_modules::services::Request)->tt_modules::services::Decision{r.deny()}
struct Ping(u8);
impl Operation for Ping {
    const ID:u8=16;
    type Reply=u8;
    fn encode(self)->u32{self.0.into()}
    fn decode(v:u32)->Option<Self>{Some(Self(v.try_into().ok()?))}
}
struct Alias;
impl Operation for Alias {
    const ID:u8=16;
    type Reply=u8;
    fn encode(self)->u32{0}
    fn decode(_:u32)->Option<Self>{Some(Self)}
}
fn handler(_: &mut (), slot:usize, _:Ping)->Option<(usize,u8)>{Some((slot,0))}
fn other(_: &mut (), slot:usize, _:Alias)->Option<(usize,u8)>{Some((slot,0))}
typed_routes!(System, () {Ping=>handler});
pub fn call()->Option<u8>{
    Client::<System,_,Routine<()>>::new(|_,_|0).request(Ping(1))
}
"""


def cases():
    yield "control", source, None
    yield "wrong_state", source.replace(
        "Routine<()>", "Routine<u8>"
    ) + """
fn other_state(_: &mut u8, slot:usize, _:Alias)->Option<(usize,u8)>{Some((slot,0))}
typed_routes!(System,u8 {Alias=>other_state});
""", (
        "E0308",
        "Alias",
    )
    for name, old, new, code, hint in [
        (
            "raw_collision",
            "{Ping=>handler}",
            "{Ping=>handler},raw {16=>raw}",
            "E0080",
            "duplicate service",
        ),
        ("wrong_argument", "Ping(1)", "Ping(false)", "E0308", "bool"),
        ("unbound_same_number", "Ping(1)", "Alias", "E0308", "Alias"),
        ("wrong_result", "call()->Option<u8>", "call()->Option<u16>", "E0308", "u16"),
        ("wrong_provider", "Ping=>handler", "Ping=>other", "E0631", "Alias"),
        (
            "duplicate",
            "Ping=>handler",
            "Ping=>handler,Alias=>other",
            "E0080",
            "duplicate service",
        ),
        ("reserved", "ID:u8=16", "ID:u8=15", "E0080", "reserved service"),
        ("ambiguous_reply", "Reply=u8", "Reply=u32", "E0277", "Into<u16>"),
    ]:
        assert old in source
        yield name, source.replace(old, new, 1), (code, hint)
    for name, body, code, hint in [
        (
            "no_priority",
            "fn f(p:With<(),u8>){SetLevel(1).init(p).unwrap();}",
            "E0277",
            "MutableLevel",
        ),
        (
            "missing_kill",
            "fn f(t:&mut Controller<Task<Recyclable<()>,Packed>,1>){tt_modules::services::task::remove(t,&mut (),0,drop);}",
            "E0277",
            "Handle",
        ),
        (
            "permanent",
            "fn f(t:Task<Dedicated,Packed>){t.retire(drop,drop,drop);}",
            "E0599",
            "retire",
        ),
        (
            "wrong_finalizer",
            "fn f(t:With<Packed,u8>){((|_:u16|{}),drop).finish(t);}",
            "E0308",
            "With<_, u16>",
        ),
    ]:
        yield name, source + "\nuse tt_modules::task::*;\n" + body, (code, hint)


def run(out, target):
    args = [
        "rustc",
        "--edition=2021",
        "--crate-type=rlib",
        "--target",
        target,
        "-Cpanic=abort",
        "-Ldependency=.",
    ]
    for folder in ["modules", "composition"]:
        name = "tt_" + folder
        sp.run(
            args + ["--crate-name", name, Path.cwd() / folder / "src/lib.rs"],
            cwd=out,
            check=True,
        )
        args.extend(["--extern", name + "=lib" + name + ".rlib"])
    report = {}
    for key, body, expected in cases():
        r = sp.run(
            args + ["--crate-name", "consumer", "-"],
            cwd=out,
            input=body,
            text=True,
            capture_output=True,
        )
        if expected:
            code, hint = expected
            if (
                not r.returncode
                or "error[" + code + "]" not in r.stderr
                or hint not in r.stderr
            ):
                raise RuntimeError(key, r.stderr)
        else:
            r.check_returncode()
        report[key] = expected or "compiled"
    return report


with tempfile.TemporaryDirectory() as out:
    results = {t: run(out, t) for t in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu")}
    print(json.dumps(results, indent=2))
