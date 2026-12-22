#![forbid(unsafe_code)]
//! Dynamic lifecycle extension. The service arms one PIT handoff per batch.
extern crate alloc;
use super::*;
use alloc::boxed::Box;
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
    scheduler::{
        sparse::{Ordered, Policy, Sparse},
        Multi, RoundRobin,
    },
};

pub const SLICE: u8 = 2;
type Backend = Sparse<fn(usize) -> Box<dyn Policy>>;
pub type Tasks =
    Controller<FreeList<4>, Constant<16>, 4, 4, true, Multi<4, 4, true, RoundRobin, Backend>>;
fn fifo(_: usize) -> Box<dyn Policy> {
    Box::new(Ordered::new(|_, _| false))
}
pub fn controller() -> Tasks {
    let queues = if cfg!(retained) {
        Backend::retained(fifo)
    } else {
        Backend::new(fifo)
    };
    Controller::from_fresh(
        Allocator::new(FreeList::new(SIZE * COUNT)),
        Multi::fresh(SLICE as u16, RoundRobin, queues),
    )
}
use tt_api::{Batch, Output};
use tt_lifecycle::{self as lifecycle, BATCHES};
struct BatchPort;
impl Output for BatchPort {
    fn send(&mut self, bytes: &[u8]) -> bool {
        emit(bytes);
        true
    }
}
impl Batch for BatchPort {
    fn current(&mut self) -> u32 {
        call(12, 0, 0)
    }
    fn spawn_worker(&mut self) -> Option<u32> {
        let id = service(8, [SIZE, 1, worker as usize]);
        (id != u32::MAX).then_some(id)
    }
    fn handoff(&mut self, batch: usize) {
        require(interrupts_enabled());
        let live = arena::stats()[0];
        require(live > 0 && interrupts_enabled());
        require(call(13, batch, 0) == 1);
        while call(14, 0, 0) != 0 {
            wait_for_irq()
        }
    }
    fn finish(&mut self, batch: usize) {
        call(15, batch, 0);
    }
}
pub extern "C" fn worker() -> ! {
    require(lifecycle::worker(&mut BatchPort).is_ok());
    call(2, 0, 0);
    fatal()
}
pub fn batches() {
    require(lifecycle::batches(&mut BatchPort).is_ok())
}
pub fn prepare(tasks: &mut Tasks, batch: usize) {
    require(!interrupts_enabled());
    require(tasks.replace_policy(4, fifo(4)).is_err());
    let mut foreign = fifo(1);
    foreign.push(0);
    require(tasks.replace_policy(1, foreign).is_err());
    if batch % 2 == 1 {
        let old = tasks
            .replace_policy(1, Box::new(Ordered::new(|a, b| a > b)))
            .ok()
            .unwrap();
        require(old.first().is_none());
    }
    require(!interrupts_enabled());
}
fn report() {
    for n in arena::stats() {
        let mut buf = [0; 10];
        let mut pos = buf.len();
        let mut x = n;
        loop {
            pos -= 1;
            buf[pos] = b'0' + (x % 10) as u8;
            x /= 10;
            if x == 0 {
                break;
            }
        }
        write(b" ");
        write(&buf[pos..]);
    }
    write(b"\n");
}
pub fn complete(tasks: &mut Tasks, batch: usize) {
    require((1..4).all(|id| tasks.get(id).is_none()));
    if cfg!(retained) && batch % 2 == 1 {
        drop(tasks.replace_policy(1, fifo(1)).ok().unwrap());
    }
    let [live, peak, calls, frees, failed] = arena::stats();
    require(failed == 0);
    require((live > 0) == cfg!(retained));
    require((calls == frees) == (live == 0));
    require(peak >= live && peak <= 1024);
    write(b" PIT");
    report();
    if batch + 1 == BATCHES {
        // Already executing on the dedicated interrupt stack. Never resume
        // the retired parent after releasing its task stack.
        tasks.terminate().unwrap();
        drop(core::mem::replace(tasks, controller()));
        let [live, _, calls, frees, failed] = arena::stats();
        require((live, calls, failed) == (0, frees, 0));
        write(b"DROP");
        report();
        arena::exercise();
        require(!interrupts_enabled());
        write(b"PASS\n");
        stop()
    }
}
