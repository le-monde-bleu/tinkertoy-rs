//! Gateway scheduling recipe. Slot 0 is the permanent idle frame.
#![no_std]
#![forbid(unsafe_code)]
mod controller;
pub use controller::{Controller, Sink, READERS, SLOTS};
use tt_modules::scheduler::{
    assembly::{Assembler, Block, Create, Fifo, Keep, Standard, Wake},
    Multi, RoundRobin,
};

type ReadyQueue = Fifo<SLOTS>;
type WaitQueue = Fifo<SLOTS>;
type Core = Multi<SLOTS, 1, false, RoundRobin, ReadyQueue, (), ()>;
tt_modules::schedule_profile!(pub Routes {Create => Keep, Block => Standard, Wake => Keep});
type Scheduler = Assembler<Core, Routes>;

pub type ReaderSet<B> = Controller<B, Scheduler, WaitQueue>;
pub type Readers = ReaderSet<[u8; 32]>;
impl<B: Sink<32>> Default for ReaderSet<B> {
    fn default() -> Self {
        let core = Core::with_storage((), RoundRobin, ReadyQueue::default());
        Self::new(Scheduler::new(core), WaitQueue::default())
    }
}
