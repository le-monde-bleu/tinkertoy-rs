//! One input stream and one application, driven by real SVC transitions on LM3S811.
#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(all(feature = "threads", feature = "preempt"))]
compile_error!("event preemption cannot be selected for threads");
#[cfg(all(
    not(feature = "threads"),
    any(
        feature = "linked",
        feature = "sparse",
        feature = "one",
        feature = "four",
        feature = "untimed",
        feature = "packed",
        feature = "attributes",
        feature = "freelist"
    )
))]
compile_error!("thread controls require threads");
#[cfg(all(feature = "linked", feature = "sparse"))]
compile_error!("select only one ready queue");
#[cfg(all(feature = "packed", feature = "attributes"))]
compile_error!("select only one task representation");
#[cfg(any(
    all(feature = "one", feature = "four"),
    all(feature = "untimed", any(feature = "one", feature = "four"))
))]
compile_error!("incompatible quantum choices");
#[cfg(all(feature = "linked", feature = "untimed"))]
compile_error!("linked constructor requires a clock");

#[allow(dead_code, unused_imports)]
#[path = "../common/arm/mod.rs"]
mod board;
#[cfg(feature = "threads")]
#[path = "threads.rs"]
mod model;
#[cfg(not(feature = "threads"))]
#[path = "events.rs"]
mod model;
use core::sync::atomic::{AtomicU32, Ordering};
use model::{sibling, Engine};
use tt_api::{Output, Sensor, Threshold};
use tt_task::task::{Call, Frame, Mapper, Request};

const COUNT: usize = if cfg!(feature = "threads") { 3 } else { 1 };
#[cfg(feature = "bitmap")]
type StackHeap<'a> = tt_compact::Bitmap<'a, 1024>;
#[cfg(not(feature = "bitmap"))]
type StackHeap<'a> = tt_memory::heap::Heap<'a, tt_memory::memory::Constant<8>>;
const INPUT: [u32; 8] = [30, 29, 29, 50, 51, 51, 20, 65];
const ROUNDS: usize = 4;

// Slots 0..12 count services. Remaining slots count switches by initiating SVC.
// Only the serialized SVC handler writes these. Read via the ELF and paused RAM.
static MATRIX_COUNTS: [AtomicU32; 17] = [const { AtomicU32::new(0) }; 17];
fn count(index: usize) {
    let v = MATRIX_COUNTS[index].load(Ordering::Relaxed);
    MATRIX_COUNTS[index].store(v + 1, Ordering::Relaxed)
}
struct State {
    engine: Engine,
    index: usize,
    wet: bool,
    finished: bool,
}
fn init() -> (State, usize) {
    let (engine, sp) = Engine::start(board::stack_tops());
    (
        State {
            engine,
            index: 0,
            wet: false,
            finished: false,
        },
        sp,
    )
}
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let Request::Service(code) = r else { return sp };
        if !self.finished {
            count(code as usize)
        }
        let a = f.args[1] as usize;
        match code {
            0 => {
                self.wet = a != 0;
                f.reply(0)
            }
            3 => {
                f.reply(INPUT[self.index % INPUT.len()]);
                self.index += 1;
            }
            4 => board::output(r, f),
            7 => f.reply(self.wet as u32),
            12 => {
                assert_eq!(self.index, INPUT.len() * ROUNDS);
                assert!(!self.wet);
                #[cfg(feature = "alloc")]
                board::arena::snapshot(0);
                self.finished = true;
                f.reply(0);
            }
            1 | 2 | 6 | 9 => {
                let next = self.engine.step(sp, code, a, f);
                if next != sp {
                    count(match code {
                        1 => 13,
                        2 => 14,
                        6 => 15,
                        _ => 16,
                    });
                }
                return next;
            }
            _ => panic!(),
        }
        sp
    }
}
fn svc(code: u32, arg: usize) -> u32 {
    board::service(code, [arg, 0, 0])
}
struct Port;
impl Output for Port {
    fn send(&mut self, bytes: &[u8]) -> bool {
        board::emit(bytes)
    }
}
impl Sensor for Port {
    fn moisture(&mut self) -> u32 {
        svc(3, 0)
    }
    fn post(&mut self, t: Threshold) {
        assert_eq!(svc(1, if t == Threshold::Dry { 2 } else { 3 }), 0)
    }
    fn replace_reader(&mut self, t: Threshold) {
        assert_eq!(svc(0, (t == Threshold::Wet) as usize), 0)
    }
}
extern "C" fn driver() -> ! {
    for _ in 0..INPUT.len() * ROUNDS {
        assert_eq!(svc(1, 1), 0);
        while svc(9, 0) != 0 {}
    }
    assert_eq!(svc(12, 0), 0);
    assert!(board::emit(&core::hint::black_box(*b"DONE")));
    board::idle()
}
fn work() {
    for _ in 0..3 {
        svc(6, 0);
    }
}
extern "C" fn reader() {
    let t = if svc(7, 0) == 0 {
        Threshold::Dry
    } else {
        Threshold::Wet
    };
    tt_monitor::sample(&mut Port, t);
    work()
}
extern "C" fn dry() {
    tt_monitor::notify(&mut Port, Threshold::Dry);
    work()
}
extern "C" fn wet() {
    tt_monitor::notify(&mut Port, Threshold::Wet);
    work()
}
fn entries() -> [usize; 4] {
    [driver as usize, reader as usize, dry as usize, wet as usize]
}
