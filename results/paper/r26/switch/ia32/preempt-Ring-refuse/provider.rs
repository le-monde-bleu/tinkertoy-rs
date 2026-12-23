#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::Pool;

#[derive(Default)]
pub struct Storage {
    used: u8,
    bytes: [u8; 2],
}
impl Pool for Storage {
    fn put(&mut self, value: u8) -> Option<usize> {
        if self.used==0 {self.used=128;return None;}let slot = self.used.trailing_ones() as usize;
        *self.bytes.get_mut(slot)? = value;
        self.used |= 1 << slot;
        Some(slot)
    }
    fn take(&mut self, slot: usize) -> Option<u8> {
        if slot >= self.bytes.len() || self.used & (1 << slot) == 0 {
            return None;
        }
        self.used &= !(1 << slot);
        Some(core::mem::take(&mut self.bytes[slot]))
    }
}
