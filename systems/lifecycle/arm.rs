#[allow(dead_code)]
#[path = "../common/arm/mod.rs"]
mod board;
use tt_memory::memory::{Allocator, Constant, FreeList};
use tt_scheduler::scheduler::{assembly::*, Multi, RoundRobin};
use tt_task::{controller::Controller, task::*};
tt_scheduler::schedule_profile!(Lifecycle {
    Create=>Higher,Wake=>Balance,Block=>Standard,Yield=>Standard,
    Terminate=>Standard
});
#[cfg(all(target_os = "none", not(feature = "dynamic-arm")))]
struct Levels;
#[cfg(all(target_os = "none", not(feature = "dynamic-arm")))]
impl PolicyMaker for Levels {
    fn create(&mut self, l: usize) -> Order {
        if l == 3 {
            |_, a, b| a > b
        } else {
            |_, _, _| false
        }
    }
}
#[cfg(not(feature = "dynamic-arm"))]
type Backend = Lazy<4, 4, Levels>;
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
extern crate alloc;
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
use {
    alloc::boxed::Box,
    tt_scheduler::scheduler::sparse::{Ordered, Policy, Sparse},
};
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
type Backend = Sparse<fn(usize) -> Box<dyn Policy>>;
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
fn backend() -> Backend {
    fn factory(l: usize) -> Box<dyn Policy> {
        if l == 3 {
            Box::new(Ordered::new(|a, b| a > b))
        } else {
            Box::new(Ordered::new(|_, _| false))
        }
    }
    if cfg!(feature = "retain-arm") {
        Backend::retained(factory)
    } else {
        Backend::new(factory)
    }
}
#[cfg(all(target_os = "none", not(feature = "dynamic-arm")))]
fn backend() -> Backend {
    Lazy::new(Levels)
}
#[cfg(all(target_os = "none", feature = "clockless"))]
type Clock = ();
#[cfg(all(target_os = "none", not(feature = "clockless")))]
type Clock = u16;
const SINGLE: bool = cfg!(all(feature = "fifo-arm", not(feature = "dynamic-arm")));
const LEVELS: usize = if SINGLE { 1 } else { 4 };
#[cfg(all(
    target_os = "none",
    any(not(feature = "fifo-arm"), feature = "dynamic-arm")
))]
type Engine = Multi<4, 4, true, RoundRobin, Backend, usize, Clock>;
#[cfg(all(
    target_os = "none",
    feature = "fifo-arm",
    not(feature = "dynamic-arm"),
    not(feature = "flat-arm")
))]
type Engine = Multi<4, 1, true, RoundRobin, Fifo<4>, usize, Clock>;
#[cfg(all(target_os = "none", feature = "flat-arm", not(feature = "dynamic-arm")))]
type Engine = Multi<4, 1, true, RoundRobin, Fifo<4>, (), Clock>;
// Keep dynamic policy construction out of the boot frame used by the
// replacement test. Inlining it adds 8 bytes of MSP on Cortex-M3.
#[cfg_attr(feature = "dynamic-arm", inline(never))]
fn make_engine() -> tt_scheduler::scheduler::Fresh<Engine> {
    #[cfg(all(feature = "fifo-arm", not(feature = "dynamic-arm")))]
    let queues = Fifo::default();
    #[cfg(any(not(feature = "fifo-arm"), feature = "dynamic-arm"))]
    let queues = backend();
    #[cfg(feature = "clockless")]
    return Engine::fresh((), RoundRobin, queues);
    #[cfg(not(feature = "clockless"))]
    Engine::fresh(2, RoundRobin, queues)
}
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
#[inline(never)]
fn check_replacement() {
    use tt_scheduler::scheduler::Event::*;
    let mut s = Multi::<4, 4, false, _, _>::assemble(1, RoundRobin, backend());
    for i in 0..4 {
        assert_eq!(s.handle(Create(i, 1)), Ok(Some(0)))
    }
    let old = s
        .replace_policy(1, Box::new(Ordered::new(|a, b| a > b)))
        .ok()
        .unwrap();
    assert_eq!(old.first(), None);
    drop(old);
    for i in [3, 2, 1] {
        assert_eq!(s.handle(Terminate), Ok(Some(i)))
    }
    assert_eq!(s.handle(Terminate), Ok(None));
}
fn check_levels() {
    let mut queues = backend();
    use tt_scheduler::scheduler::Ready;
    for (l, id) in core::hint::black_box([(1, 0), (1, 1), (3, 2), (3, 3)]) {
        queues.push(l, id, |_, _, _| false)
    }
    for (l, id) in [(3, 3), (3, 2), (1, 0), (1, 1)] {
        assert_eq!(queues.top(), Some((l, id)));
        queues.remove(l, id);
    }
    assert!(queues.top().is_none());
    #[cfg(feature = "dynamic-arm")]
    {
        let live = board::arena::snapshot(0);
        assert_eq!(live != 0, cfg!(feature = "retain-arm"));
        drop(queues);
        assert_eq!(board::arena::snapshot(1), 0);
    }
}
type Tasks =
    Controller<FreeList<4>, Constant<8>, 4, LEVELS, true, Assembler<Engine, Lifecycle>, ()>;
struct State(Tasks);
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
fn init() -> (State, usize) {
    #[cfg(feature = "dynamic-arm")]
    {
        check_replacement();
        assert_eq!(board::arena::snapshot(3), 0);
        board::arena::exercise();
    }
    check_levels();
    let tops = board::stack_tops();
    let mut c = Tasks::from_fresh(Allocator::new(FreeList::new(4096)), make_engine().profile());
    const PARENT_LEVEL: u8 = if SINGLE { 0 } else { 1 };
    c.create_at::<PARENT_LEVEL>(1024, |_| {
        Some(board::frame(tops[0], parent as usize) - board::bottom())
    })
    .unwrap();
    let sp = board::bottom() + c.get(0).unwrap().stack.sp();
    (State(c), sp)
}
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
use board::{emit as send_packet, require, service};
const CHILD_LEVEL: usize = if SINGLE { 0 } else { 3 };
const CHILD_SIZE: usize = 1024;
const COOPERATIVE: bool = SINGLE;
#[path = "../../bindings/lifecycle.rs"]
mod work;
extern "C" fn child() {
    work::child_body()
}
extern "C" fn parent() -> ! {
    #[cfg(all(feature = "print-probe", not(feature = "stack-exp")))]
    {
        extern "C" {
            fn compare_print() -> i32;
        }
        // SAFETY: the linked C probe takes no arguments and returns an int.
        assert_eq!(unsafe { compare_print() }, 1);
        assert_eq!(board::service(5, [1, 1, 0]), u32::MAX);
    }
    work::parent_body();
    #[cfg(feature = "dynamic-arm")]
    assert_eq!(board::arena::snapshot(2) != 0, cfg!(feature = "retain-arm"));
    board::emit(&core::hint::black_box(*b"PASS\n"));
    board::idle()
}
