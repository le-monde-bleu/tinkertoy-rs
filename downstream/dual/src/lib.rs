#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{rotate, Program, Thread};
fn a(t: &mut Thread) {
    t.write(b"A1\n");
    t.yield_now();
    t.write(b"A2\n");
}
fn b(t: &mut Thread) {
    t.write(b"B1\n");
    t.yield_now();
    t.write(b"B2\n");
}
pub fn program() -> Program {
    Program::Scheduled([a, b], rotate)
}
