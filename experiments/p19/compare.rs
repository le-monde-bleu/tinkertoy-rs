//! Experimental controls. Same physical transfer, different ownership of protocol state.
use core::sync::atomic::{
    AtomicBool, AtomicU32, AtomicU8,
    Ordering::{Acquire, Relaxed, Release},
};
use tt_modules::services::{
    full::Phase::{self, *},
    pool::Error,
};
#[derive(Clone, Copy, Debug)]
pub struct Key<'a> {
    word: &'a AtomicU32,
    i: usize,
    client: u8,
    k: u32,
}
impl PartialEq for Key<'_> {
    fn eq(&self, b: &Self) -> bool {
        core::ptr::eq(self.word, b.word)
            && self.i == b.i
            && self.k == b.k
            && self.client == b.client
    }
}
impl Key<'_> {
    pub fn sequence(self) -> u32 {
        self.k
    }
}
struct Cell<const N: usize> {
    word: AtomicU32,
    bytes: [AtomicU8; N],
}
pub struct Channel<const S: usize, const N: usize> {
    cells: [Cell<N>; S],
    taken: AtomicBool,
}
impl<const S: usize, const N: usize> Channel<S, N> {
    pub const fn new() -> Self {
        Self {
            cells: [const {
                Cell {
                    word: AtomicU32::new(0),
                    bytes: [const { AtomicU8::new(0) }; N],
                }
            }; S],
            taken: AtomicBool::new(false),
        }
    }
    pub fn owner(&self) -> Option<Full<'_, S, N, { u32::MAX }>> {
        Full::attach(self)
    }
    pub fn lend(&self, i: usize, k: u32) -> Option<Loan<'_, N>> {
        if k % 4 != 0 || k.checked_add(5).is_none() {
            return None;
        }
        let c = self.cells.get(i)?;
        c.word
            .compare_exchange(k + 1, k + 2, Acquire, Relaxed)
            .ok()?;
        Some(Loan(c, k, 0))
    }
}
pub struct Loan<'a, const N: usize>(&'a Cell<N>, u32, usize);
pub struct Sealed<'a, const N: usize>(&'a Cell<N>, u32);
impl<'a, const N: usize> Loan<'a, N> {
    pub fn push(&mut self, v: u8) -> bool {
        let Some(b) = self.0.bytes.get(self.2) else {
            return false;
        };
        b.store(v, Relaxed);
        self.2 += 1;
        true
    }
    pub fn finish(self) -> Result<Sealed<'a, N>, Self> {
        if self.2 != N {
            return Err(self);
        }
        self.0.word.store(self.1 + 3, Release);
        Ok(Sealed(self.0, self.1))
    }
    pub fn abort(self) {
        self.0.word.store(u32::MAX, Release)
    }
}
impl<const N: usize> Sealed<'_, N> {
    pub fn give(self) {
        self.0.word.store(self.1 + 4, Release)
    }
}
pub struct Delivery<'a>(Key<'a>);
