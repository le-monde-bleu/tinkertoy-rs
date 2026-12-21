#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::request::Queue;
pub struct Circular<T, const N: usize> {
    buf: [Option<T>; N],
    head: usize,
    len: usize,
}
impl<T: Copy, const N: usize> Default for Circular<T, N> {
    fn default() -> Self {
        const { assert!(N > 0) }
        Self {
            buf: [None; N],
            head: 0,
            len: 0,
        }
    }
}
impl<T: Copy, const N: usize> Queue<T> for Circular<T, N> {
    fn push(&mut self, v: T) -> bool {
        if self.len == N {
            return false;
        }
        self.buf[(self.head + self.len) % N] = Some(v);
        self.len += 1;
        true
    }
    fn pop(&mut self) -> Option<T> {
        if self.len == 0 {
            return None;
        }
        let v = self.buf[self.head].take();
        self.len -= 1;
        self.head = (self.head + 1) % N;
        v
    }
}
