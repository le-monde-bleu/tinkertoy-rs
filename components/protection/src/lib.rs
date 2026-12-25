//! Ordinary builds always use the checked queue. Reviewed builds bind a concrete queue.
#![no_std]
#![forbid(unsafe_code)]

use tinkertoy_rs::{
    controller::{Controller, Failure},
    identity::Requests,
    memory::{Allocator, Book, Constant},
    scheduler::{Fits, Multi, RoundRobin, State},
    transfer::Transport,
};
pub use tinkertoy_rs::{
    identity::Ticket,
    memory::{Fast, FreeList},
    request::{Ring, Shift},
    scheduler::Linked,
};
use tt_control::WithQueue;
use tt_resource_guards::CheckedBook;
#[cfg(not(feature = "bound"))]
use tt_resource_guards::CheckedReady;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Request(Ticket, u16);
impl Request {
    pub fn serial(self) -> u16 {
        self.1
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ResultRecord {
    pub request: Request,
    pub byte: u8,
    pub goal: u8,
}
/// Two input lanes; one optional outstanding acknowledgement shared by both.
/// A copied record is a view. Only this owner can accept an acknowledgement.
pub struct Delivery<'a, const HOLD: bool, Q: Transport<Ticket> = Ring<Ticket>> {
    owner: Ticket,
    last: u16,
    lanes: WithQueue<'a, 2, Q>,
    pending: Option<ResultRecord>,
}
impl<'a, const HOLD: bool, Q: Transport<Ticket>> Delivery<'a, HOLD, Q> {
    pub fn new(buffers: &'a mut [[u8; 1]; 2]) -> Option<Self> {
        Some(Self {
            owner: Requests::<1>::new()?.begin()?,
            last: 0,
            lanes: WithQueue::pair(buffers),
            pending: None,
        })
    }
    pub fn issue(&mut self, lane: u8) -> Option<Request> {
        let id = self.last.checked_add(1)?;
        if !self.lanes.command(1, id, lane) {
            return None;
        }
        self.last = id;
        Some(Request(self.owner, id))
    }
    fn event(&mut self, r: Request, op: u8, value: u8) -> bool {
        r.0 == self.owner && self.lanes.command(op, r.1, value)
    }
    pub fn write(&mut self, r: Request, value: u8) -> bool {
        self.event(r, 2, value)
    }
    pub fn stop(&mut self, r: Request) -> bool {
        self.event(r, 3, 0)
    }
    pub fn give(&mut self, r: Request) -> bool {
        self.event(r, 4, 0)
    }
    pub fn notice(&mut self, r: Request) -> bool {
        self.event(r, 5, 0)
    }
    pub fn cancel(&mut self, r: Request) -> bool {
        self.event(r, 6, 0)
    }
    /// Reject before taking the result. A hook must stage its own effects.
    pub fn commit(
        &mut self,
        r: Request,
        accept: impl FnOnce(u8) -> Option<u8>,
    ) -> Option<ResultRecord> {
        if r.0 != self.owner || (HOLD && self.pending.is_some()) {
            return None;
        }
        let (byte, goal) = self.lanes.try_consume(r.1, accept)?;
        let record = ResultRecord {
            request: r,
            byte,
            goal,
        };
        if HOLD {
            self.pending = Some(record)
        }
        Some(record)
    }
}
impl<Q: Transport<Ticket>> Delivery<'_, true, Q> {
    pub fn pending(&self) -> Option<ResultRecord> {
        self.pending
    }
    pub fn ack(&mut self, echo: ResultRecord) -> bool {
        if self.pending != Some(echo) {
            return false;
        }
        self.pending = None;
        true
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Task(usize, Ticket);
impl Task {
    pub fn slot(self) -> usize {
        self.0
    }
}
enum FrameState {
    Live,
    Saved(usize),
    Closed,
}
struct Slot {
    task: Task,
    base: usize,
    frame: FrameState,
}
type Schedule<Q> = Multi<2, 4, true, RoundRobin, Q>;
#[cfg(not(feature = "bound"))]
pub type Domain<B, Q = Linked<2, 4>> = Machine<B, CheckedReady<Q, 2, 4>>;
#[cfg(not(feature = "bound"))]
impl<B: Book, Q: Fits<2, 4>> Domain<B, Q> {
    pub fn new(book: B, limit: usize, queue: Q) -> Option<Self> {
        Self::create(book, limit, CheckedReady::new(queue))
    }
}
// The checked manifest emits a concrete type and initialization expression.
// No generic constructor can inject a provider into an unguarded Machine.
#[cfg(feature = "bound")]
include!(concat!(env!("OUT_DIR"), "/binding.rs"));
/// Owns logical task records only. No operation releases the port's physical PSP.
pub struct Machine<B, Q> {
    control: Controller<CheckedBook<B, 2>, Constant<8>, 2, 4, true, Schedule<Q>>,
    ids: Requests,
    slots: [Option<Slot>; 2],
}
impl<B: Book, Q: Fits<2, 4>> Machine<B, Q> {
    fn create(book: B, limit: usize, queue: Q) -> Option<Self> {
        if limit < 128 {
            return None;
        }
        Some(Self {
            control: Controller::from_fresh(
                Allocator::new(CheckedBook::new(book, limit, 8)),
                Multi::fresh(1, RoundRobin, queue),
            ),
            ids: Requests::new()?,
            slots: [None, None],
        })
    }
    fn slot(&self, t: Task) -> Option<&Slot> {
        self.slots.get(t.0)?.as_ref().filter(|s| s.task == t)
    }
    pub fn current(&self) -> Option<Task> {
        Some(self.slots[self.control.current()?].as_ref()?.task)
    }
    pub fn register(&mut self, level: u8, init: impl FnOnce() -> bool) -> Result<Task, Failure> {
        if level >= 4 {
            return Err(Failure::InvalidLevel);
        }
        let tag = self.ids.begin().ok_or(Failure::Full)?;
        self.ids.cancel();
        let mut base = 0;
        let id = self.control.create(128, level, |b| {
            base = b.offset();
            init().then_some(base + 64)
        })?;
        let task = Task(id, tag);
        self.slots[id] = Some(Slot {
            task,
            base,
            frame: FrameState::Live,
        });
        Ok(task)
    }
    pub fn rotate(&mut self) {
        self.control.yield_now()
    }
    /// A 64-byte model frame inside a 128-byte logical extent. Validate before saving.
    pub fn park(&mut self, t: Task, offset: usize) -> bool {
        if self.current() != Some(t)
            || self.control.state(t.0 ^ 1) != Some(State::Ready)
            || offset > 64
            || offset % 8 != 0
        {
            return false;
        }
        let base = self.slot(t).unwrap().base;
        self.control.save_current(base + offset).unwrap();
        self.control.block().unwrap();
        self.slots[t.0].as_mut().unwrap().frame = FrameState::Saved(offset);
        true
    }
    pub fn saved(&self, t: Task) -> Option<&usize> {
        match &self.slot(t)?.frame {
            FrameState::Saved(p) => Some(p),
            _ => None,
        }
    }
    pub fn wake(&mut self, t: Task) -> bool {
        if self.saved(t).is_none() || self.control.wake(t.0).is_err() {
            return false;
        }
        self.slots[t.0].as_mut().unwrap().frame = FrameState::Live;
        true
    }
    /// Consumes the last resume right. Shared frame borrows must have ended.
    pub fn discard(&mut self, t: Task) -> bool {
        if self.saved(t).is_none() {
            return false;
        }
        self.slots[t.0].as_mut().unwrap().frame = FrameState::Closed;
        true
    }
    pub fn retire(&mut self, t: Task) -> bool {
        if !matches!(self.slot(t).map(|s| &s.frame), Some(FrameState::Closed))
            || self.control.state(t.0) != Some(State::Blocked)
        {
            return false;
        }
        self.control.kill_with(t.0, |_| {}).unwrap();
        self.slots[t.0] = None;
        true
    }
}
