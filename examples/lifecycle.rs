//! Fig. 12 test image, deliberately separate from the permanent Gateway.
#![cfg_attr(target_os = "none", no_std, no_main)]
#[cfg(not(target_os = "none"))]
fn main() {
    println!("Build with tools/build.py --probes")
}
#[cfg(target_os = "none")]
#[allow(dead_code)]
mod board;
#[cfg(target_os = "none")]
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
    task::*,
};
#[cfg(target_os = "none")]
const ROLE: u8 = 3;
#[cfg(target_os = "none")]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(target_os = "none")]
use tinkertoy_rs::scheduler::{assembly::*, Multi, RoundRobin};
#[cfg(target_os = "none")]
tinkertoy_rs::schedule_profile!(Lifecycle {
    Create=>Higher,Wake=>Balance,Block=>Standard,Yield=>Standard,
    Terminate=>Standard
});
#[cfg(target_os = "none")]
struct Levels;
#[cfg(target_os = "none")]
impl PolicyMaker for Levels {
    fn create(&mut self, l: usize) -> Order {
        if l == 3 {
            |_, a, b| a > b
        } else {
            |_, _, _| false
        }
    }
}
#[cfg(target_os = "none")]
type Engine = Multi<4, 4, true, RoundRobin, Lazy<4, 4, Levels>>;
#[cfg(target_os = "none")]
fn check_levels() {
    let mut queues = Lazy::<4, 4, _>::new(Levels);
    use tinkertoy_rs::scheduler::Ready;
    for (l, id) in core::hint::black_box([(1, 0), (1, 1), (3, 2), (3, 3)]) {
        queues.push(l, id, |_, _, _| false)
    }
    for (l, id) in [(3, 3), (3, 2), (1, 0), (1, 1)] {
        assert_eq!(queues.top(), Some((l, id)));
        queues.remove(l, id);
    }
    assert!(queues.top().is_none());
}
#[cfg(target_os = "none")]
type Tasks = Controller<FreeList<4>, Constant<8>, 4, 4, true, Assembler<Engine, Lifecycle>, ()>;
#[cfg(target_os = "none")]
struct State(Tasks);
#[cfg(target_os = "none")]
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
#[cfg(target_os = "none")]
fn init() -> (State, usize) {
    check_levels();
    let tops = board::stack_tops();
    let mut c = Tasks::assemble(
        Allocator::new(FreeList::new(4096)),
        Assembler::new(Engine::assemble(2, RoundRobin, Lazy::new(Levels))),
    );
    c.create(1024, 1, |_| {
        Some(board::frame(tops[0], parent as usize) - board::bottom())
    })
    .unwrap();
    let sp = board::bottom() + c.get(0).unwrap().stack.sp();
    (State(c), sp)
}
#[cfg(target_os = "none")]
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let id = self.0.current().unwrap();
        let lo = board::base(id);
        assert!(sp >= lo && sp + 64 <= lo + 1024);
        self.0.save_current(id * 1024 + sp - lo).unwrap();
        match r {
            Request::Service(8) if f.args[1] == 1024 => {
                let _ = self.0.create_from(f, |b, entry| {
                    if entry != child as usize as u32 {
                        return None;
                    }
                    let base = board::base(b.offset() / 1024);
                    Some(b.offset() + board::frame(base + 1024, entry as usize) - base)
                });
            }
            Request::Service(2) if id != 0 => self.0.terminate().unwrap(),
            Request::Service(9) => self.0.yield_now(),
            Request::Service(10) if id != 0 => self.0.block().unwrap(),
            Request::Service(11) => {
                let result = self.0.wake(f.args[1] as usize);
                f.reply(result.is_ok() as u32)
            }
            _ => board::output(r, f),
        }
        let next = self.0.current().unwrap();
        let t = self.0.get(next).unwrap();
        board::base(t.stack.allocation.offset() / 1024)
            + (t.stack.sp() - t.stack.allocation.offset())
    }
}
#[cfg(target_os = "none")]
extern "C" fn child() {
    let guard = [0x55u8; 16];
    board::emit(&core::hint::black_box(*b"start "));
    board::service(10, [0; 3]);
    assert_eq!(core::hint::black_box(guard), [0x55u8; 16]);
    board::emit(&core::hint::black_box(*b"resume "));
}
#[cfg(target_os = "none")]
extern "C" fn parent() -> ! {
    #[cfg(all(feature = "print-probe", not(feature = "stack-exp")))]
    unsafe {
        extern "C" {
            fn compare_print() -> i32;
        }
        assert_eq!(compare_print(), 1);
        assert_eq!(board::service(5, [1, 1, 0]), u32::MAX);
    }
    assert_eq!(board::service(8, [1024, 3, 0]), u32::MAX);
    for _ in 0..6 {
        let id = board::service(8, [1024, 3, child as usize]);
        assert_eq!(id, 1);
        board::emit(&core::hint::black_box(*b"parent "));
        assert_eq!(board::service(11, [id as usize, 0, 0]), 1);
        board::emit(&core::hint::black_box(*b"exit\n"));
    }
    board::emit(&core::hint::black_box(*b"PASS\n"));
    board::idle()
}
