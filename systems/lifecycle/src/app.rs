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
include!("recipe.rs");
#[cfg(not(all(test, feature = "parent-kill")))]
#[cfg(not(n6_checked))]
include!("system.rs");
#[cfg(n6_checked)]
include!("../../checked-lifecycle/profile.rs");
#[cfg(all(test, feature = "parent-kill"))]
lifecycle! {
    memory: free_list, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, kill
}
#[cfg(test)]
use crate::{base, emit, frame, idle, probe as guards, service, SLOT};
#[cfg(test)]
mod audit;

// Reifying a function item at two sites need not yield the same address.
// Publish each entry once for both submission and validation.
static ENTRIES: [extern "C" fn() -> !; 2] = [parent, child];
fn entry_for(id: usize) -> usize {
    ENTRIES[id] as usize
}

pub struct State(Tasks, u32);
impl State {
    pub fn new() -> (Self, usize) {
        let mut s = Self(crate::assembly::assemble::<System>(), 0);
        assert_eq!(s.spawn(0, entry_for(0)), 0);
        let sp = s.resume();
        (s, sp)
    }
    fn spawn(&mut self, id: usize, entry: usize) -> u32 {
        let level = if id == 0 { 0 } else { L - 1 };
        self.0
            .create_initialized(SLOT, level as u8, |block, _| {
                // Physical slot and scheduler ID must agree for both machine ports.
                if block.offset() != id * SLOT
                    || block.size() != SLOT
                    || entry != entry_for(id)
                {
                    return None;
                }
                let lo = base(id);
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
    fn resume(&self) -> usize {
        let id = self.current();
        let stack = &self.0.get(id).unwrap().stack;
        base(id) + (stack.sp - stack.allocation.offset())
    }
    fn dispatch(&mut self, sp: usize, code: u32, arg: usize) -> Option<u32> {
        let id = self.current();
        let offset = sp.checked_sub(base(id)).unwrap();
        assert!(offset < SLOT);
        self.0.save_current(id * SLOT + offset).unwrap();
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
                    self.0.kill_with(1, finish).unwrap()
                } else {
                    self.0.terminate_with(finish).unwrap();
                    // The caller's stack has been returned. Neither port may
                    // write the service result through its saved frame.
                    return None;
                }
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
    call(if KILL { 10 } else { 2 });
    unreachable!()
}
extern "C" fn parent() -> ! {
    assert_eq!(call(8), u32::MAX);
    for i in 0..application::CYCLES {
        assert_eq!(service(8, [entry_for(1), 0, 0]), 1);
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
            assert_eq!(call(2), 0);
        }
        assert_eq!(call(13), if COUNTED { i as u32 + 1 } else { 0 });
    }
    let _ = emit(&core::hint::black_box(*b"PASS\n"));
    idle()
}
