#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{Console, Program};
fn hello(c: &Console) {
    c.write(b"Hello World!\n");
}
pub fn program() -> Program {
    Program::Events(&[hello])
}
