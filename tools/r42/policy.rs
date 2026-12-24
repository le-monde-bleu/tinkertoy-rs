#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{Program, Ready, TaskId, Thread};
fn a(t: &mut Thread) {
    t.write(b"A1\n");
    t.yield_now();
    t.write(b"A2\n");
}
fn b(t: &mut Thread) {
    t.write(b"B1\n");
    t.yield_now();
    t.write(b"B2\n");
    t.yield_now();
    t.write(b"B3\n");
}
// Fixed arrival order, release a task only at completion.
fn fifo(r: Ready<'_>) -> TaskId<'_> {
    r.get(0).or_else(|| r.get(1)).unwrap()
}
// Task 1 has higher priority. The initial boot task is always 0.
fn priority(r: Ready<'_>) -> TaskId<'_> {
    r.get(1).or_else(|| r.get(0)).unwrap()
}
// Two-slot FIFO with the yielding task inserted at the tail.
fn queue(r: Ready<'_>) -> TaskId<'_> {
    let mut slots = [None; 2];
    let mut n = 0;
    for i in [r.previous() ^ 1, r.previous()] {
        if let Some(id) = r.get(i) {
            slots[n] = Some(id);
            n += 1;
        }
    }
    slots[0].unwrap()
}
pub fn program() -> Program {
    Program::Scheduled([a, b], tt_foundation::rotate)
}
