#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{Program, Thread};
fn first(t: &mut Thread) {
    let local = core::hint::black_box(*b"A2\n");
    t.write(b"A1\n");
    t.yield_now();
    t.write(&local);
}
fn second(t: &mut Thread) {
    let local = core::hint::black_box(*b"B2\n");
    t.write(b"B1\n");
    t.yield_now();
    t.write(&local);
    t.yield_now();
    t.write(b"B3\n");
}
pub fn program() -> Program {
    Program::Threads([first, second])
}
