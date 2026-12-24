//! Typed lifecycle workload shared by both trap adapters.
#![forbid(unsafe_code)]
#![allow(dead_code, unused_imports)]
use tinkertoy_rs::{
    controller::{Controller, Fields},
    memory::*,
    scheduler::assembly::Block,
    scheduler::{self, assembly::*, Multi, RoundRobin},
    task,
};
#[cfg(feature = "alloc")]
extern crate alloc;
#[cfg(feature = "alloc")]
use {
    alloc::boxed::Box,
    scheduler::sparse::{Ordered, Policy, Sparse},
};
#[cfg(feature = "alloc")]
fn factory(_: usize) -> Box<dyn Policy> {
    Box::new(Ordered::new(|_, _| false))
}
struct Levels;
impl PolicyMaker for Levels {
    fn create(&mut self, _: usize) -> Order {
        |_, _, _| false
    }
}
struct Feedback;
impl scheduler::Rules for Feedback {
    fn demote(level: usize) -> bool {
        level > 0
    }
}
#[cfg(target_arch = "arm")]
use super::board::{base, emit, frame, idle, service};
#[cfg(target_arch = "arm")]
const SLOT: usize = 1024;
#[cfg(target_arch = "x86")]
use super::{emit, frame, idle, service, SIZE as SLOT};
#[cfg(target_arch = "x86")]
fn base(id: usize) -> usize {
    super::top(id) - SLOT
}
include!(env!("ASSEMBLY"));

// Exercise physical relocation in the kill profile without changing task IDs.
fn slot(offset: usize) -> usize {
    let i = offset / SLOT;
    assert!(i < 4);
    if KILL && (i == 1 || i == 2) {
        3 - i
    } else {
        i
    }
}
pub struct State(Tasks, u32, Option<tinkertoy_rs::stacks::Writeback>);
impl State {
    pub fn new() -> (Self, usize) {
        let mut s = Self(tasks(), 0, None);
        assert_eq!(s.spawn(0, parent as usize), 0);
        let sp = s.resume();
        (s, sp)
    }
    fn spawn(&mut self, id: usize, entry: usize) -> u32 {
        let level = if id == 0 { 0 } else { L - 1 };
        self.0
            .create_initialized(SLOT, level as u8, |block, _| {
                // The backing arena has four whole slots. Validate before constructing any frame.
                if block.offset() % SLOT != 0
                    || block.offset() / SLOT >= 4
                    || block.size() != SLOT
                    || entry
                        != if id == 0 {
                            parent as usize
                        } else {
                            child as usize
                        }
                {
                    return None;
                }
                let lo = base(slot(block.offset()));
                let sp = frame(lo + SLOT, entry);
                if CHECKED && (sp < lo || sp >= lo + SLOT || sp % 4 != 0) {
                    return None;
                }
                Some(block.offset() + sp.checked_sub(lo)?)
            })
            .map_or(u32::MAX, |n| n as u32)
    }
    pub fn current(&self) -> usize {
        self.0.current().unwrap()
    }
    pub fn physical(&self) -> usize {
        slot(
            self.0
                .get(self.current())
                .unwrap()
                .stack
                .allocation
                .offset(),
        )
    }
    fn resume(&mut self) -> usize {
        let sp = self.0.activate().unwrap();
        assert_eq!(slot(sp), self.physical());
        base(slot(sp)) + sp % SLOT
    }
    fn dispatch(&mut self, sp: usize, code: u32, arg: usize) -> Option<u32> {
        let id = self.current();
        let start = self.0.get(id).unwrap().stack.allocation.offset();
        let offset = sp.checked_sub(base(slot(start))).unwrap();
        assert!(offset < SLOT);
        self.0.save_current(start + offset).unwrap();
        match code {
            8 if id == 0 && self.0.get(1).is_none() => return Some(self.spawn(1, arg)),
            2 if (!KILL && id == 1)
                || (KILL && id == 0 && self.0.state(1) == Some(scheduler::State::Blocked)) =>
            {
                let count = &mut self.1;
                let finish = |_: Props| {
                    if COUNTED {
                        *count += 1
                    }
                };
                if KILL {
                    if self.0.kill_with(1, finish).is_err() {
                        return Some(u32::MAX);
                    }
                } else {
                    self.0.terminate_with(finish).unwrap();
                    // The caller's stack has been returned. Neither port may
                    // write the service result through its saved frame.
                    return None;
                }
            }
            // A deferred service reply uses the same saved-frame boundary as
            // a delayed receive. Neither the parent nor a stale ticket supplies an SP.
            16 if id == 1 => {
                self.0.block().unwrap();
                self.2 = Some(self.0.hold_reply(id).unwrap());
                return None;
            }
            18 if id == 0 => {
                let Some(key) = self.2.as_ref() else {
                    return Some(0);
                };
                let ok = self.0.write_reply(key, |saved| {
                    let i = slot(saved);
                    let addr = base(i) + saved % SLOT;
                    #[cfg(target_arch = "arm")]
                    super::board::blocked_reply(i, addr, 37);
                    #[cfg(target_arch = "x86")]
                    super::reply(addr, 37);
                });
                return Some(ok as u32);
            }
            9 => self.0.yield_now(),
            10 if id == 1 => self.0.block().unwrap(),
            11 if id == 0 => return Some(self.0.wake(1).is_ok() as u32),
            12 => self.0.tick(),
            13 if id == 0 => return Some(self.1),
            14 if id == 0 => self.0.set_priority(1, 0).unwrap(),
            15 if id == 1 => self.0.set_priority(1, (L - 1) as u8).unwrap(),
            _ => return Some(u32::MAX),
        }
        Some(0)
    }
}
#[cfg(target_arch = "arm")]
impl task::Mapper<task::Frame> for State {
    type Next = usize;
    fn route(&mut self, r: task::Request, f: &mut task::Frame) -> usize {
        use task::*;
        match r {
            Request::Tick => {
                // Same transition as IA-32 PIT. Never reply into an IRQ frame.
                let _ = self.dispatch(f as *mut Frame as usize, 12, 0);
            }
            // No physical receive endpoint in Lifecycle. Keep the active task.
            Request::Receive => return f as *mut Frame as usize,
            Request::Service(n) if n != 4 => {
                let sp = f as *mut Frame as usize;
                if let Some(result) = self.dispatch(sp, n as u32, f.args[1] as usize) {
                    f.reply(result);
                }
            }
            _ => {
                super::board::output(r, f);
                return f as *mut Frame as usize;
            }
        }
        self.resume()
    }
}
#[cfg(target_arch = "x86")]
impl State {
    pub fn tick(&mut self, sp: usize) -> usize {
        let _ = self.dispatch(sp, 12, 0);
        self.resume()
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        sp
    }
    pub fn service(&mut self, sp: usize, r: super::Request) -> usize {
        if let Some(result) = self.dispatch(sp, r.code, r.a) {
            super::reply(sp, result);
        }
        self.resume()
    }
}
fn call(n: u32) -> u32 {
    service(n, [0; 3])
}
fn mark(b: u8) {
    let _ = emit(&core::hint::black_box([b]));
}
extern "C" fn child() -> ! {
    mark(b'S');
    let value = application::worker(core::hint::black_box(41));
    call(10);
    if L > 1 {
        call(15);
    }
    for _ in 0..TICKS {
        call(12);
    }
    mark(value);
    call(if KILL { 16 } else { 2 });
    unreachable!()
}
extern "C" fn parent() -> ! {
    assert_eq!(call(8), u32::MAX);
    for i in 0..application::CYCLES {
        assert_eq!(service(8, [child as usize, 0, 0]), 1);
        mark(b'C');
        for _ in 0..TICKS {
            call(12);
        }
        mark(b'T');
        call(9);
        call(14);
        assert_eq!(call(11), 1);
        mark(b'W');
        call(9);
        if KILL {
            assert_eq!(call(2), u32::MAX);
            assert_eq!(call(11), 0);
            assert_eq!(call(18), 1);
            assert_eq!(call(18), 0);
            assert_eq!(call(2), 0);
        }
        assert_eq!(call(13), if COUNTED { i as u32 + 1 } else { 0 });
    }
    let _ = emit(&core::hint::black_box(*b"PASS\n"));
    idle()
}
