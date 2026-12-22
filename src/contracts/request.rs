//! Single-flight request components for the sampler. Calls must be serialized.
use crate::identity::{Requests, Ticket};

pub trait Rule: Default {
    type Key: Copy;
    const DRAIN: bool = false;
    fn begin(&mut self) -> Option<Self::Key>;
    fn accept(&mut self, k: Self::Key) -> bool;
    fn cancel(&mut self) {}
    fn restart(&mut self) {}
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

/// Outcomes of one serialized device poll. Overflow terminates the current wait.
#[derive(Debug, Eq, PartialEq)]
pub enum Poll {
    Idle,
    Queued,
    Overflow(bool),
}

/// Owns one source, queue, and identity rule. A successful completion is
/// consumed here before the application wakes a task. Rule and transport
/// behavior (FIFO, progress, cancellation) remain backend obligations.
///
/// ```compile_fail,E0382
/// use tinkertoy_rs::request::*;
/// type P=Packet<tinkertoy_rs::identity::Ticket>;
/// type D=RequestDomain<Tagged,Ring<P>,Timer<P>>;
/// let q=Ring::default();
/// let a=D::bind(Tagged::default(),q,Timer::default());
/// let b=D::bind(Tagged::default(),q,Timer::default());
/// ```
pub struct RequestDomain<R, Q, S> {
    rule: R,
    queue: Q,
    source: S,
    waiting: bool,
    converting: bool,
    sample: Option<u8>,
}
impl<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>> Default
    for RequestDomain<R, Q, S>
{
    fn default() -> Self {
        Self::bind(R::default(), Q::default(), S::default())
    }
}
impl<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>> RequestDomain<R, Q, S> {
    /// Backends must be idle at binding time.
    pub fn bind(rule: R, queue: Q, source: S) -> Self {
        Self {
            rule,
            queue,
            source,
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
        self.waiting = true;
        self.source.submit(Packet { key, value });
        self.converting = true;
        true
    }
    pub fn tick(&mut self) -> Poll {
        let Some(p) = self.source.tick() else {
            return Poll::Idle;
        };
        self.converting = false;
        if self.queue.push(p) {
            Poll::Queued
        } else {
            Poll::Overflow(self.cancel().0)
        }
    }
    pub fn cancel(&mut self) -> (bool, u8) {
        let mut cost = 0;
        if R::DRAIN {
            cost = self.source.stop();
            self.converting = false;
            while self.queue.pop().is_some() {}
        }
        let pending = core::mem::take(&mut self.waiting);
        if pending {
            self.rule.cancel();
        }
        (pending, cost)
    }
    pub fn restart(&mut self) -> (bool, u8) {
        let result = self.cancel();
        self.rule.restart();
        self.sample = None;
        result
    }
    /// Last accepted value. Cancellation does not erase a completed sample.
    pub fn sample(&self) -> Option<u8> {
        self.sample
    }
    pub fn deliver(&mut self) -> Option<u8> {
        let p = self.queue.pop()?;
        self.commit(p)
    }
    pub fn forward_to(&mut self, target: &mut Self) -> Option<u8> {
        target.commit(self.queue.pop()?)
    }
    fn commit(&mut self, p: Packet<R::Key>) -> Option<u8> {
        if !self.waiting || !self.rule.accept(p.key) {
            return None;
        }
        self.waiting = false;
        self.sample = Some(p.value);
        self.sample
    }
}
