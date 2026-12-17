//! Offset allocators. Offsets are relative to a caller-owned, aligned arena.
//! Tokens belong to one book. A book never dereferences a caller's memory.
use core::marker::PhantomData;
pub trait Aligner {
    fn size(bytes: usize) -> Option<usize>;
}
pub struct Constant<const A: usize>;
pub type Exact = Constant<1>;
impl<const A: usize> Aligner for Constant<A> {
    fn size(n: usize) -> Option<usize> {
        if !A.is_power_of_two() || n == 0 {
            return None;
        }
        Some(n.checked_add(A - 1)? & !(A - 1))
    }
}
pub struct PowerOfTwo;
impl Aligner for PowerOfTwo {
    fn size(n: usize) -> Option<usize> {
        if n == 0 {
            None
        } else {
            n.checked_next_power_of_two()
        }
    }
}
#[derive(Debug, PartialEq, Eq)]
pub struct Block {
    start: usize,
    len: usize,
}
impl Block {
    pub fn offset(&self) -> usize {
        self.start
    }
    pub fn size(&self) -> usize {
        self.len
    }
    pub fn bytes<'a>(&self, arena: &'a mut [u8]) -> Option<&'a mut [u8]> {
        arena.get_mut(self.start..self.start + self.len)
    }
}
pub trait Book {
    fn take(&mut self, size: usize) -> Option<Block>;
    fn put(&mut self, block: Block) -> Result<(), Block>;
}
pub struct Allocator<B, A>(pub B, PhantomData<A>);
impl<B: Book, A: Aligner> Allocator<B, A> {
    pub fn new(book: B) -> Self {
        Self(book, PhantomData)
    }
    pub fn allocate(&mut self, size: usize) -> Option<Block> {
        self.0.take(A::size(size)?)
    }
    pub fn free(&mut self, b: Block) -> Result<(), Block> {
        self.0.put(b)
    }
}
/// Ordered occupied extents, free gaps are implicit and merge on removal.
pub struct FreeList<const N: usize> {
    capacity: usize,
    used: [(usize, usize); N],
    len: usize,
}
impl<const N: usize> FreeList<N> {
    pub const fn new(capacity: usize) -> Self {
        Self {
            capacity,
            used: [(0, 0); N],
            len: 0,
        }
    }
}
impl<const N: usize> Book for FreeList<N> {
    fn take(&mut self, len: usize) -> Option<Block> {
        if self.len == N || len == 0 {
            return None;
        }
        let mut start = 0;
        for i in 0..=self.len {
            let end = if i == self.len {
                self.capacity
            } else {
                self.used[i].0
            };
            if end - start >= len {
                self.used.copy_within(i..self.len, i + 1);
                self.used[i] = (start, len);
                self.len += 1;
                return Some(Block { start, len });
            }
            start = end + self.used[i].1;
        }
        None
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        let Some(i) = self.used[..self.len]
            .iter()
            .position(|x| *x == (b.start, b.len))
        else {
            return Err(b);
        };
        self.used.copy_within(i + 1..self.len, i);
        self.len -= 1;
        Ok(())
    }
}
/// Bitmap pool, one trailing-zero operation for the fast path.
pub struct Pool<const SIZE: usize, const FAST: bool> {
    free: u32,
    mask: u32,
}
pub type Fixed<const S: usize> = Pool<S, false>;
pub type Fast<const S: usize> = Pool<S, true>;
impl<const S: usize, const F: bool> Pool<S, F> {
    pub fn new(count: u32) -> Self {
        assert!(count <= 32 && S != 0 && S.checked_mul(count as usize).is_some());
        let mask = if count == 32 {
            u32::MAX
        } else {
            (1 << count) - 1
        };
        Self { free: mask, mask }
    }
}
impl<const S: usize, const F: bool> Book for Pool<S, F> {
    fn take(&mut self, size: usize) -> Option<Block> {
        if size == 0 || size > S || self.free == 0 {
            return None;
        }
        let i = if F {
            self.free.trailing_zeros()
        } else {
            (0..32).find(|i| self.free & (1 << i) != 0)?
        };
        self.free &= !(1 << i);
        Some(Block {
            start: i as usize * S,
            len: S,
        })
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        if b.len != S || b.start % S != 0 || b.start / S >= 32 {
            return Err(b);
        }
        let bit = 1 << (b.start / S);
        if self.mask & !self.free & bit == 0 {
            return Err(b);
        }
        self.free |= bit;
        Ok(())
    }
}
/// A standalone binary tree with one occupied-subtree bit per node.
/// Only move-only allocation tokens may be returned to this book.
pub struct Buddy<const BYTES: usize> {
    bits: [u8; BYTES],
    unit: usize,
    capacity: usize,
}
impl<const B: usize> Buddy<B> {
    pub fn new(unit: usize, leaves: usize) -> Self {
        assert!(unit.is_power_of_two() && leaves.is_power_of_two() && leaves <= B * 4);
        Self {
            bits: [0; B],
            unit,
            capacity: unit.checked_mul(leaves).unwrap(),
        }
    }
    fn busy(&self, node: usize) -> bool {
        self.bits[node / 8] & (1 << (node % 8)) != 0
    }
    fn mark(&mut self, i: usize, b: bool) {
        let mask = 1 << (i % 8);
        if b {
            self.bits[i / 8] |= mask
        } else {
            self.bits[i / 8] &= !mask
        }
    }
    fn find(&mut self, i: usize, span: usize, want: usize) -> Option<usize> {
        if span == want {
            if self.busy(i) {
                return None;
            }
            self.mark(i, true);
            return Some(0);
        }
        if self.busy(i) && !self.busy(2 * i) && !self.busy(2 * i + 1) {
            return None;
        }
        let half = span / 2;
        let off = self
            .find(2 * i, half, want)
            .or_else(|| self.find(2 * i + 1, half, want).map(|x| x + half))?;
        self.mark(i, true);
        Some(off)
    }
}
impl<const B: usize> Book for Buddy<B> {
    fn take(&mut self, size: usize) -> Option<Block> {
        if size == 0 || size > self.capacity {
            return None;
        }
        let len = size.max(self.unit).next_power_of_two();
        Some(Block {
            start: self.find(1, self.capacity, len)?,
            len,
        })
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        if !b.len.is_power_of_two()
            || b.len < self.unit
            || b.start >= self.capacity
            || b.start % b.len != 0
            || b.len > self.capacity
        {
            return Err(b);
        }
        let mut i = self.capacity / b.len + b.start / b.len;
        if !self.busy(i) || (b.len > self.unit && (self.busy(i * 2) || self.busy(i * 2 + 1))) {
            return Err(b);
        }
        self.mark(i, false);
        while i > 1 {
            i /= 2;
            self.mark(i, self.busy(2 * i) || self.busy(2 * i + 1))
        }
        Ok(())
    }
}
