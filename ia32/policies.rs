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
    Controller::assemble(
        Allocator::new(FreeList::new(SIZE * COUNT)),
        Multi::assemble(SLICE as u16, RoundRobin, queues),
    )
}
fn interrupts() -> bool {
    let flags: u32;
    unsafe { asm!("pushfd","pop {}",out(reg) flags) };
    flags & 512 != 0
}
pub extern "C" fn worker() -> ! {
    let id = call(12, 0, 0);
    assert!((1..=3).contains(&id));
    emit(&core::hint::black_box([b'0' + id as u8]));
    call(2, 0, 0);
    panic!()
}
const BATCHES: usize = 8;
pub fn batches() {
    for batch in 0..BATCHES {
        let guard = core::hint::black_box([batch as u8; 32]);
        for i in 1..=3 {
            assert_eq!(service(8, [SIZE, 1, worker as usize]), i);
        }
        assert_eq!(service(8, [SIZE, 1, worker as usize]), u32::MAX);
        assert!(interrupts());
        let live = arena::stats()[0];
        assert!(live > 0 && interrupts());
        assert_eq!(call(13, batch, 0), 1);
        // A tick can arrive before the first poll. Only IRQ0 decrements this count.
        while call(14, 0, 0) != 0 {
            unsafe { asm!("hlt") }
        }
        assert_eq!(core::hint::black_box(guard), [batch as u8; 32]);
        call(15, batch, 0);
    }
}
pub fn prepare(tasks: &mut Tasks, batch: usize) {
    assert!(!interrupts());
    assert!(tasks.replace_policy(4, fifo(4)).is_err());
    let mut foreign = fifo(1);
    foreign.push(0);
    assert!(tasks.replace_policy(1, foreign).is_err());
    if batch % 2 == 1 {
        let old = tasks
            .replace_policy(1, Box::new(Ordered::new(|a, b| a > b)))
            .ok()
            .unwrap();
        assert!(old.first().is_none());
    }
    assert!(!interrupts());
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
    assert!((1..4).all(|id| tasks.get(id).is_none()));
    if cfg!(retained) && batch % 2 == 1 {
        drop(tasks.replace_policy(1, fifo(1)).ok().unwrap());
    }
    let [live, peak, calls, frees, failed] = arena::stats();
    assert_eq!(failed, 0);
    assert_eq!(live > 0, cfg!(retained));
    assert_eq!(calls == frees, live == 0);
    assert!(peak >= live && peak <= 1024);
    write(b" PIT");
    report();
    if batch + 1 == BATCHES {
        // Already executing on the dedicated interrupt stack. Never resume
        // the retired parent after releasing its task stack.
        tasks.terminate().unwrap();
        drop(core::mem::replace(tasks, controller()));
        let [live, _, calls, frees, failed] = arena::stats();
        assert_eq!((live, calls, failed), (0, frees, 0));
        write(b"DROP");
        report();
        arena::exercise();
        assert!(!interrupts());
        write(b"PASS\n");
        stop()
    }
}
