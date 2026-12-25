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
