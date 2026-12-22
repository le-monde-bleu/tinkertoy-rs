#![no_std]
#![forbid(unsafe_code)]

//! Application-facing capabilities. No register words, service IDs or entry addresses.
pub trait Output {
    /// True only if all bytes were accepted.
    fn send(&mut self, bytes: &[u8]) -> bool;
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Threshold {
    Dry,
    Wet,
}
pub trait Sensor: Output {
    fn moisture(&mut self) -> u32;
    fn post(&mut self, event: Threshold);
    fn replace_reader(&mut self, next: Threshold);
}
pub trait Valve: Output {
    fn water(&mut self) -> u32;
    fn alert(&mut self);
    /// Returns whether the physical state changed.
    fn set_open(&mut self, open: bool) -> bool;
}
pub trait Packets: Output {
    /// False means that the destination does not contain a complete frame.
    fn receive(&mut self, frame: &mut [u8; 32]) -> bool;
}
pub trait Tasks: Output {
    /// Start the registered child and give it a chance to block before returning.
    fn spawn_child(&mut self) -> Option<u32>;
    fn block(&mut self);
    fn wake(&mut self, id: u32) -> bool;
}
pub trait Batch: Output {
    fn spawn_worker(&mut self) -> Option<u32>;
    fn current(&mut self) -> u32;
    fn handoff(&mut self, index: usize);
    fn finish(&mut self, index: usize);
}
