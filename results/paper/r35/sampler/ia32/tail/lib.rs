#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::Pool;

/// Allocate the highest vacant index first. Returned indices are opaque.
pub struct Tail<const N: usize>([Option<u8>; N]);
pub type Storage = Tail<2>;

impl<const N: usize> Default for Tail<N> {
    fn default() -> Self {
        Self([None; N])
    }
}
impl<const N: usize> Pool for Tail<N> {
    fn put(&mut self, value: u8) -> Option<usize> {
        let index = self.0.iter().rposition(Option::is_none)?;
        self.0[index] = Some(value);
        Some(index)
    }
    fn take(&mut self, index: usize) -> Option<u8> {
        self.0.get_mut(index)?.take()
    }
}
