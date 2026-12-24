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
#[cfg(target_os = "none")]
#[cfg(not(feature = "dynamic-arm"))]
type Backend = Lazy<4, 4, Levels>;
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
extern crate alloc;
#[cfg(all(target_os = "none", feature = "dynamic-arm"))]
use {
    alloc::boxed::Box,
    tinkertoy_rs::scheduler::sparse::{Ordered, Policy, Sparse},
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
#[cfg(target_os = "none")]
const SINGLE: bool = cfg!(all(feature = "fifo-arm", not(feature = "dynamic-arm")));
#[cfg(target_os = "none")]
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
#[cfg(target_os = "none")]
// Keep dynamic policy construction out of the boot frame used by the
// replacement test. Inlining it adds 8 bytes of MSP on Cortex-M3.
#[cfg_attr(feature = "dynamic-arm", inline(never))]
fn make_engine() -> tinkertoy_rs::scheduler::Fresh<Engine> {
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
    use tinkertoy_rs::scheduler::Event::*;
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
#[cfg(target_os = "none")]
fn check_levels() {
    let mut queues = backend();
    use tinkertoy_rs::scheduler::Ready;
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
#[cfg(target_os = "none")]
type Tasks =
    Controller<FreeList<4>, Constant<8>, 4, LEVELS, true, Assembler<Engine, Lifecycle>, ()>;
#[cfg(target_os = "none")]
struct State(Tasks);
#[cfg(target_os = "none")]
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
#[cfg(target_os = "none")]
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
    c.create_at::<PARENT_LEVEL>(1024, |b| {
        let i = b.offset() / 1024;
        Some(b.offset() + board::frame(tops[i], parent as usize) - board::base(i))
    })
    .unwrap();
    let saved = c.activate().unwrap();
    let sp = board::base(saved / 1024) + saved % 1024;
    (State(c), sp)
}
#[cfg(target_os = "none")]
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let id = self.0.current().unwrap();
        let begin = self.0.get(id).unwrap().stack.allocation.offset();
        let lo = board::base(begin / 1024);
        assert!(sp >= lo && sp + 64 <= lo + 1024);
        self.0.save_current(begin + (sp - lo)).unwrap();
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
        let saved = self.0.activate().unwrap();
        let owner = self
            .0
            .get(self.0.current().unwrap())
            .unwrap()
            .stack
            .allocation
            .offset()
            / 1024;
        assert_eq!(saved / 1024, owner);
        board::base(owner) + saved % 1024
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
#[cfg(all(target_os = "none", feature = "transfer-probe"))]
use tinkertoy_rs::modules as lease;
#[cfg(all(target_os = "none", feature = "transfer-probe"))]
#[inline(never)]
fn transfer_probe() {
    use tinkertoy_rs::{
        request::Ring,
        transfer::{Notice, OneShot, Phase, Refusal},
    };
    let mut storage = [0];
    let mut a = lease::Sampler::<OneShot, Ring<()>>::new(&mut storage);
    a.start().unwrap();
    a.restart();
    assert!(a.write(core::hint::black_box(41)) && a.stop() && a.release());
    assert!(a.start() == Err(Refusal::Busy));
    assert!(a.signal() == Notice::Queued);
    assert!(!a.dispatch(|_, _| panic!()));
    assert!(a.state() == (1, Phase::Free, None));
    a.start().unwrap();
    assert!(a.write(core::hint::black_box(42)));
    assert!(a.signal() == Notice::Queued);
    assert!(!a.dispatch(|_, _| panic!()));
    assert!(a.stop() && a.release());
    assert!(a.dispatch(|app, v| {
        assert!(v == 42 && app.state() == (1, Phase::Free, Some(42)));
        app.start().unwrap();
    }));
    assert!(a.cancel() && a.stop() && a.release() && a.reset());
    board::emit(&core::hint::black_box(*b"R14 PASS\n"));
}

#[cfg(target_os = "none")]
extern "C" fn parent() -> ! {
    #[cfg(feature = "transfer-probe")]
    transfer_probe();
    #[cfg(all(feature = "print-probe", not(feature = "stack-exp")))]
    {
        assert_eq!(board::print_test(), 1);
        assert_eq!(board::service(5, [1, 1, 0]), u32::MAX);
    }
    let level = if SINGLE { 0 } else { 3 };
    assert_eq!(board::service(8, [1024, level, 0]), u32::MAX);
    for _ in 0..6 {
        let id = board::service(8, [1024, level, child as usize]);
        assert_eq!(id, 1);
        if SINGLE {
            board::service(9, [0; 3]);
        }
        board::emit(&core::hint::black_box(*b"parent "));
        assert_eq!(board::service(11, [id as usize, 0, 0]), 1);
        board::emit(&core::hint::black_box(*b"exit\n"));
    }
    #[cfg(feature = "dynamic-arm")]
    assert_eq!(board::arena::snapshot(2) != 0, cfg!(feature = "retain-arm"));
    board::emit(&core::hint::black_box(*b"PASS\n"));
    board::idle()
}
