//! Executable R10/R11 comparison, shared by host tests and ARM footprint probes.
//! One background task, one recyclable sampler. All calls are serialized.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::Controller,
    identity::{Requests, Ticket},
    memory::{Allocator, Constant, FreeList},
};
type Tasks = Controller<FreeList<2>, Constant<8>, 2, 4, true>;

pub trait Rule: Default {
    type Key: Copy;
    const DRAIN: bool = false;
    fn begin(&mut self) -> Option<Self::Key>;
    fn accept(&mut self, k: Self::Key) -> bool;
    fn cancel(&mut self) {}
    fn restart(&mut self) {}
}
#[derive(Default)]
pub struct Slot;
impl Rule for Slot {
    type Key = ();
    fn begin(&mut self) -> Option<()> {
        Some(())
    }
    fn accept(&mut self, _: ()) -> bool {
        true
    }
}
#[derive(Default)]
pub struct Drain;
impl Rule for Drain {
    type Key = ();
    const DRAIN: bool = true;
    fn begin(&mut self) -> Option<()> {
        Some(())
    }
    fn accept(&mut self, _: ()) -> bool {
        true
    }
}
#[derive(Default)]
pub struct Generation(u32);
impl Rule for Generation {
    type Key = u32;
    fn begin(&mut self) -> Option<u32> {
        Some(self.0)
    }
    fn accept(&mut self, k: u32) -> bool {
        k == self.0
    }
    fn restart(&mut self) {
        self.0 = self.0.checked_add(1).expect("task generation exhausted")
    }
}
/// Local counter only works for permanently private completion channels.
#[derive(Default)]
pub struct Local(u32);
impl Rule for Local {
    type Key = u32;
    fn begin(&mut self) -> Option<u32> {
        self.0 = self.0.checked_add(1)?;
        Some(self.0)
    }
    fn accept(&mut self, k: u32) -> bool {
        k == self.0
    }
}
pub struct Tagged<const L: u32 = { u32::MAX }>(Requests<L>);
impl<const L: u32> Default for Tagged<L> {
    fn default() -> Self {
        Self(Requests::new().expect("test domain exhausted"))
    }
}
impl<const L: u32> Rule for Tagged<L> {
    type Key = Ticket;
    fn begin(&mut self) -> Option<Ticket> {
        self.0.begin()
    }
    fn accept(&mut self, k: Ticket) -> bool {
        self.0.accept(k)
    }
    fn cancel(&mut self) {
        self.0.cancel();
    }
}

#[derive(Clone, Copy)]
pub struct Packet<K> {
    key: K,
    value: u8,
}
pub trait Queue<T: Copy>: Default {
    fn push(&mut self, x: T) -> bool;
    fn pop(&mut self) -> Option<T>;
}
pub struct Shift<T>([Option<T>; 2]);
impl<T> Default for Shift<T> {
    fn default() -> Self {
        Self([None, None])
    }
}
impl<T: Copy> Queue<T> for Shift<T> {
    fn push(&mut self, x: T) -> bool {
        if let Some(cell) = self.0.iter_mut().find(|s| s.is_none()) {
            *cell = Some(x);
            true
        } else {
            false
        }
    }
    fn pop(&mut self) -> Option<T> {
        let p = self.0[0];
        self.0 = [self.0[1], None];
        p
    }
}
pub struct Ring<T> {
    cells: [Option<T>; 2],
    first: usize,
}
impl<T> Default for Ring<T> {
    fn default() -> Self {
        Self {
            cells: [None, None],
            first: 0,
        }
    }
}
impl<T: Copy> Queue<T> for Ring<T> {
    fn push(&mut self, x: T) -> bool {
        let i = if self.cells[self.first].is_none() {
            self.first
        } else {
            1 - self.first
        };
        if self.cells[i].is_some() {
            return false;
        }
        self.cells[i] = Some(x);
        true
    }
    fn pop(&mut self) -> Option<T> {
        let p = self.cells[self.first].take()?;
        self.first = 1 - self.first;
        Some(p)
    }
}

/// Timer is disarmable. Device is a non-cancellable, one-shot mock conversion.
/// Its completion is guaranteed after exactly three simulated ticks.
pub trait Source<T>: Default {
    fn submit(&mut self, x: T);
    fn tick(&mut self) -> Option<T>;
    fn stop(&mut self) -> u8;
}
pub struct Timer<T>(Option<T>);
impl<T> Default for Timer<T> {
    fn default() -> Self {
        Self(None)
    }
}
impl<T> Source<T> for Timer<T> {
    fn submit(&mut self, x: T) {
        assert!(self.0.replace(x).is_none())
    }
    fn tick(&mut self) -> Option<T> {
        self.0.take()
    }
    fn stop(&mut self) -> u8 {
        self.0 = None;
        0
    }
}
pub struct Device<T>(Option<T>, u8);
impl<T> Default for Device<T> {
    fn default() -> Self {
        Self(None, 0)
    }
}
impl<T> Source<T> for Device<T> {
    fn submit(&mut self, x: T) {
        assert!(self.0.replace(x).is_none());
        self.1 = 3
    }
    fn tick(&mut self) -> Option<T> {
        self.1 = self.1.saturating_sub(1);
        if self.1 == 0 {
            self.0.take()
        } else {
            None
        }
    }
    fn stop(&mut self) -> u8 {
        let cost = self.1;
        while self.1 > 0 {
            self.tick();
        }
        cost
    }
}

pub struct Sampler<R: Rule, Q, S> {
    tasks: Tasks,
    rule: R,
    queue: Q,
    source: S,
    waiting: bool,
    converting: bool,
    sample: Option<u8>,
}
impl<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>> Sampler<R, Q, S> {
    pub fn new() -> Self {
        let mut tasks = Tasks::new(Allocator::new(FreeList::<2>::new(128)), 2);
        assert_eq!(tasks.create(64, 1, |b| Some(b.offset())), Ok(0));
        assert_eq!(tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
        Self {
            tasks,
            rule: R::default(),
            queue: Q::default(),
            source: S::default(),
            waiting: false,
            converting: false,
            sample: None,
        }
    }
    pub fn start(&mut self, value: u8) -> bool {
        if self.waiting || self.converting {
            return false;
        }
        let Some(key) = self.rule.begin() else {
            return false;
        };
        self.tasks.block().unwrap();
        self.waiting = true;
        self.source.submit(Packet { key, value });
        self.converting = true;
        true
    }
    // One producer. A full queue aborts the current wait, never overwrites older records.
    pub fn tick(&mut self) -> bool {
        let Some(p) = self.source.tick() else {
            return false;
        };
        self.converting = false;
        if !self.queue.push(p) {
            self.cancel();
            return false;
        }
        true
    }
    pub fn cancel(&mut self) -> u8 {
        let mut cost = 0;
        if R::DRAIN {
            cost = self.source.stop();
            self.converting = false;
            while self.queue.pop().is_some() {}
        }
        if core::mem::take(&mut self.waiting) {
            self.rule.cancel();
            self.tasks.wake(1).unwrap();
        }
        cost
    }
    pub fn restart(&mut self) -> u8 {
        let cost = self.cancel();
        self.tasks.kill(1).unwrap();
        self.rule.restart();
        assert_eq!(self.tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
        self.sample = None;
        cost
    }
    pub fn deliver(&mut self) -> bool {
        let Some(p) = self.queue.pop() else {
            return false;
        };
        self.commit(p)
    }
    // Test a shared completion path with the packet of another live instance.
    #[allow(dead_code)]
    pub fn forward_to(&mut self, target: &mut Self) -> bool {
        let Some(p) = self.queue.pop() else {
            return false;
        };
        target.commit(p)
    }
    fn commit(&mut self, p: Packet<R::Key>) -> bool {
        if !self.waiting || !self.rule.accept(p.key) {
            return false;
        }
        self.tasks.wake(1).unwrap();
        self.sample = Some(p.value);
        self.waiting = false;
        true
    }
    pub fn state(&self) -> (usize, Option<u8>) {
        (self.tasks.current().unwrap(), self.sample)
    }
}
