//! Single-core startup. The owner receives one console, never a raw frame.
#![no_std]
#![forbid(unsafe_code)]

#[derive(Debug, PartialEq, Eq)]
pub enum Event {
    Byte(u8),
    Tick,
    Overrun,
}

pub trait Console {
    fn fail(&self) -> !;
    fn send(&mut self, byte: u8);
    fn poll(&mut self) -> Option<Event>;
    fn yield_now(&mut self);
}

/// The second task can yield but has no UART handle. Both tasks are permanent.
pub trait System {
    const TIMER: bool = false;
    const RX: bool = false;
    const WORKER: Option<fn(fn()) -> !> = None;
    fn start(console: impl Console) -> !;
}

/// A single statically reserved stack. The header is outside this range.
#[derive(Clone, Copy)]
pub struct Window<const F: usize, const A: usize> {
    base: usize,
    len: usize,
}
impl<const F: usize, const A: usize> Window<F, A> {
    pub fn new(base: usize, len: usize) -> Self {
        Self { base, len }
    }
    pub fn frame(self, sp: usize) -> bool {
        sp % A == 0
            && self.base <= usize::MAX - self.len
            && self.len >= F
            && sp.wrapping_sub(self.base) <= self.len - F
    }
    pub fn payload(self, sp: usize, addr: usize, len: usize) -> bool {
        self.frame(sp)
            && addr >= sp + F
            && addr
                .checked_add(len)
                .is_some_and(|end| end <= self.base + self.len)
    }
}
