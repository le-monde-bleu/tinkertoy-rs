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
#[cfg(feature = "bounded-sparse")]
use crate::bounded::Sparse;
#[cfg(not(test))]
use tt_startup::{invoke,write};
#[cfg(test)]
use crate::{invoke,write};
use tt_startup::{Action, Context, Device, Policy, Trap, DEFAULT as SLOT};
include!("recipe.rs");
#[cfg(not(test))]
include!("system.rs");
#[cfg(test)]
include!("audit.rs");
pub struct State(Tasks, u32);
impl Policy<4> for State {
    const STACKS: [usize; 4] = [SLOT; 4];
    const DIRECT: bool = true;
    const DEFER_WORKERS: bool = true;
    const RX: bool = false;
    const TIMER: bool = false;
    fn boot() -> Self {
        let mut s = Self(crate::assembly::assemble::<System>(), 0);
        assert_eq!(s.spawn(0, 0), 0);
        s
    }
    fn main(_: Device) -> ! {
        parent()
    }
    fn worker(_: Device) -> ! {
        child()
    }
    fn handle(&mut self, c: Context, t: Trap, a: u32) -> Action {
        let id = c.current;
        assert_eq!(self.current(), id);
        let Trap::Service(n @ 16..=255) = t else {
            return Action::Run(id, u32::MAX);
        };
        assert!(c.offset < SLOT);
        self.0.save_current(id * SLOT + c.offset).unwrap();
        let value = self.dispatch(n as u32 - 16, a as usize);
        let next = self.current();
        match value {
            None => Action::Retire(next),
            Some(0) if n == 18 && KILL => Action::Discard { slot: 1, next },
            Some(1) if n == 24 => Action::Restart {
                slot: 1,
                next,
                result: 1,
            },
            Some(v) => Action::Run(next, v),
        }
    }
}
impl State {
    fn spawn(&mut self, id: usize, entry: usize) -> u32 {
        let level = if id == 0 { 0 } else { L - 1 };
        self.0
            .create_initialized(SLOT, level as u8, |block, _| {
                // Physical slot and scheduler ID must agree for both machine ports.
                if block.offset() != id * SLOT || block.size() != SLOT || entry != id {
                    return None;
                }
                // Logical offsets only. Actual restore frames belong to tt-startup.
                if CHECKED && block.offset() % 4 != 0 {
                    return None;
                }
                Some(block.offset())
            })
            .map_or(u32::MAX, |n| n as u32)
    }
    pub fn current(&self) -> usize {
        self.0.current().unwrap()
    }
    fn dispatch(&mut self, code: u32, arg: usize) -> Option<u32> {
        let id = self.current();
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
fn call(n: u8) -> u32 {
    invoke(n + 16, 0)
}
fn mark(b: u8) {
    write(&[b])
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
        assert_eq!(invoke(24, 1), 1);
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
    write(b"PASS\n");
    crate::idle()
}
