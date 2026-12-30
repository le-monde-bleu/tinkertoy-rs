//! One slot per permanent worker. No borrowed pointer crosses a trap.
use core::sync::atomic::{
    AtomicU8,
    Ordering::{Acquire, Relaxed, Release},
};
use tt_irrigation::{FrameSink, READERS};

const FREE: u8 = 0;
const FILL: u8 = 1;
const READY: u8 = 2;
const READ: u8 = 3;
struct Slot {
    state: AtomicU8,
    bytes: [AtomicU8; 32],
}
static POOL: [Slot; READERS] = [const {
    Slot {
        state: AtomicU8::new(FREE),
        bytes: [const { AtomicU8::new(0) }; 32],
    }
}; READERS];

// A lost writer leaves a closed slot. There is no cancellation or task retirement.
pub(super) struct Writer {
    slot: &'static Slot,
    used: u8,
}
pub(super) fn reserve(id: usize) -> Option<Writer> {
    let slot = POOL.get(id.checked_sub(1)?)?;
    slot.state
        .compare_exchange(FREE, FILL, Acquire, Relaxed)
        .ok()?;
    Some(Writer { slot, used: 0 })
}
impl FrameSink for Writer {
    fn push(&mut self, byte: u8) -> bool {
        self.slot.bytes[self.used as usize].store(byte, Relaxed);
        self.used += 1;
        self.used == 32
    }
    fn publish(self) {
        assert_eq!(self.used, 32);
        self.slot.state.store(READY, Release);
    }
}
pub(super) struct Frame(pub(super) [u8; 32]);
pub(super) fn take(id: u32) -> Option<Frame> {
    let slot = POOL.get(id.checked_sub(1)? as usize)?;
    slot.state
        .compare_exchange(READY, READ, Acquire, Relaxed)
        .ok()?;
    let bytes = core::array::from_fn(|i| slot.bytes[i].load(Relaxed));
    slot.state.store(FREE, Release);
    Some(Frame(bytes))
}
