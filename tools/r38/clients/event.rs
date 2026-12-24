#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{Console, Program};
fn sample(c: &Console) {
    c.write(b"SAMPLE\n");
}
fn alarm(c: &Console) {
    c.write(b"ALARM\n");
}
pub fn program() -> Program {
    Program::Events(&[sample, alarm])
}
