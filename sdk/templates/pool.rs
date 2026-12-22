#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::app::Pool;

/// A two-slot staging backend. Keys must remain valid until take.
#[derive(Default)]
pub struct Storage([Option<u8>; 2]);
impl Pool for Storage {
    fn put(&mut self, v: u8) -> Option<usize> {
        let i = self.0.iter().position(Option::is_none)?;
        self.0[i] = Some(v);
        Some(i)
    }
    fn take(&mut self, i: usize) -> Option<u8> {
        self.0.get_mut(i)?.take()
    }
}
