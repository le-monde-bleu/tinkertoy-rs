#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::modules::Pool;
pub struct Bitmap<const N: usize> {
    data: [u8; N],
    used: u8,
}
impl<const N: usize> Default for Bitmap<N> {
    fn default() -> Self {
        const { assert!(N > 0 && N <= 8) }
        Self {
            data: [0; N],
            used: 0,
        }
    }
}
impl<const N: usize> Pool for Bitmap<N> {
    fn put(&mut self, v: u8) -> Option<usize> {
        let i = self.used.trailing_ones() as usize;
        *self.data.get_mut(i)? = v;
        self.used |= 1 << i;
        Some(i)
    }
    fn take(&mut self, i: usize) -> Option<u8> {
        if i >= N || self.used & (1 << i) == 0 {
            return None;
        }
        self.used &= !(1 << i);
        Some(core::mem::take(&mut self.data[i]))
    }
}
