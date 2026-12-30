//! Gateway scheduling recipe. Slot 0 is the permanent idle frame.
#![no_std]
#![forbid(unsafe_code)]
pub const READERS: usize = 3;
pub const SLOTS: usize = READERS + 1;
pub use tt_modules::services::requests::Sink;
pub type Controller<B, S, Q> =
    tt_modules::services::requests::Requests<B, S, Q, SLOTS, READERS, 32>;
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
pub fn readers<B: Sink<32>>() -> ReaderSet<B> {
    let core = Core::with_storage((), RoundRobin, ReadyQueue::default());
    ReaderSet::new(Scheduler::new(core), WaitQueue::default())
}
