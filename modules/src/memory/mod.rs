//! Offset allocators. Offsets are relative to a caller-owned, aligned arena.
//! Tokens belong to one book. A book never dereferences a caller's memory.
use core::{cell::RefCell, marker::PhantomData};
pub mod heap;

/// Round the request size, not an arbitrary physical address.
pub trait Aligner {
    fn size(bytes: usize) -> Option<usize>;
}
pub struct Constant<const A: usize>;
pub type Exact = Constant<1>;
impl<const A: usize> Aligner for Constant<A> {
    fn size(n: usize) -> Option<usize> {
        if A == 0 || n == 0 {
            return None;
        }
        n.checked_add((A - n % A) % A)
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
/// A raw bookkeeping interval carries no access or release authority.
#[derive(Debug, PartialEq, Eq)]
pub struct Extent {
    pub start: usize,
    pub len: usize,
}

/// A successful take must reserve a disjoint interval at least as large as
/// requested. Returning this exact interval once must succeed. No reentry.
pub trait Book {
    fn take(&mut self, size: usize) -> Option<Extent>;
    fn put(&mut self, extent: Extent) -> Result<(), Extent>;
}

/// Downstream allocators supply their own move-only guard. Dropping an
/// unpublished allocation must undo it. A rejected free returns the guard.
pub trait Allocate {
    type Block<'a>
    where
        Self: 'a;
    fn allocate(&self, size: usize) -> Option<Self::Block<'_>>;
    fn free<'a>(&self, block: Self::Block<'a>) -> Result<(), Self::Block<'a>>
    where
        Self: 'a;
}

/// Ownership is tied to a live book, not to its address encoded as an integer.
pub struct Block<'a, B: Book> {
    owner: Option<&'a RefCell<B>>,
    extent: Extent,
}
impl<B: Book> Block<'_, B> {
    pub fn offset(&self) -> usize {
        self.extent.start
    }
    pub fn size(&self) -> usize {
        self.extent.len
    }
    // Clear the owner only after commit. Option<&...> needs no extra flag.
    fn release(&mut self) -> bool {
        let Some(owner) = self.owner else { return true };
        let extent = Extent {
            start: self.offset(),
            len: self.size(),
        };
        if owner.borrow_mut().put(extent).is_err() {
            return false;
        }
        self.owner = None;
        true
    }
}
impl<B: Book> Drop for Block<'_, B> {
    fn drop(&mut self) {
        assert!(self.release(), "book rejected its live interval");
    }
}

pub struct Allocator<B, A>(RefCell<B>, PhantomData<A>);
impl<B: Book, A: Aligner> Allocator<B, A> {
    pub const fn new(book: B) -> Self {
        Self(RefCell::new(book), PhantomData)
    }
}
impl<B: Book, A: Aligner> Allocate for Allocator<B, A> {
    type Block<'a> = Block<'a, B> where Self: 'a;
    fn allocate(&self, size: usize) -> Option<Self::Block<'_>> {
        let len = A::size(size)?;
        if size == 0 || len < size {
            return None;
        }
        let extent = self.0.borrow_mut().take(len)?;
        Some(Block {
            owner: Some(&self.0),
            extent,
        })
    }
    fn free<'a>(&self, mut b: Self::Block<'a>) -> Result<(), Self::Block<'a>>
    where
        Self: 'a,
    {
        if !b.owner.is_some_and(|owner| core::ptr::eq(owner, &self.0)) || !b.release() {
            return Err(b);
        }
        Ok(())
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
    fn take(&mut self, len: usize) -> Option<Extent> {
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
                return Some(Extent { start, len });
            }
            start = end + self.used[i].1;
        }
        None
    }
    fn put(&mut self, b: Extent) -> Result<(), Extent> {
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
/// Bit positions outside the logical length are always zero.
struct BitVector<const WORDS: usize> {
    words: [u32; WORDS],
    count: usize,
}
impl<const W: usize> BitVector<W> {
    pub fn new(count: usize, ones: bool) -> Self {
        assert!(count.div_ceil(32) <= W);
        Self {
            count,
            words: core::array::from_fn(|i| {
                let bits = count.saturating_sub(i * 32).min(32);
                if ones {
                    u32::MAX.checked_shr((32 - bits) as u32).unwrap_or(0)
                } else {
                    0
                }
            }),
        }
    }
    pub fn contains(&self, i: usize) -> bool {
        i < self.count && self.words[i / 32] & (1 << (i % 32)) != 0
    }
    pub fn set(&mut self, i: usize, value: bool) -> bool {
        if i >= self.count {
            return false;
        }
        let m = 1 << (i % 32);
        if value {
            self.words[i / 32] |= m
        } else {
            self.words[i / 32] &= !m
        }
        true
    }
    pub fn indices(
        &self,
        range: core::ops::RangeInclusive<usize>,
    ) -> impl DoubleEndedIterator<Item = usize> + '_ {
        let end = (*range.end()).min(self.count.saturating_sub(1));
        (*range.start()..=end).filter(|&i| self.contains(i))
    }
    pub fn first(&self) -> Option<usize> {
        let (i, w) = self.words.iter().enumerate().find(|(_, w)| **w != 0)?;
        Some(i * 32 + w.trailing_zeros() as usize)
    }
}
/// Bitmap pool, one trailing-zero operation for the fast path.
pub struct Pool<
    const SIZE: usize,
    const FAST: bool,
    const WORDS: usize = 1,
    const STRICT: bool = true,
> {
    free: BitVector<WORDS>,
}
pub type Fixed<const S: usize, const W: usize = 1> = Pool<S, false, W>;
pub type Fast<const S: usize, const W: usize = 1> = Pool<S, true, W>;
/// Optional size class accepting any nonzero request up to S bytes.
pub type Bounded<const S: usize, const F: bool, const W: usize = 1> = Pool<S, F, W, false>;
impl<const S: usize, const F: bool, const W: usize, const E: bool> Pool<S, F, W, E> {
    pub fn new(count: u32) -> Self {
        let count = count as usize;
        const {
            assert!(S != 0);
        }
        assert!(count.div_ceil(32) <= W && S.checked_mul(count).is_some());
        Self {
            free: BitVector::new(count, true),
        }
    }
}
impl<const S: usize, const F: bool, const W: usize, const E: bool> Book for Pool<S, F, W, E> {
    fn take(&mut self, size: usize) -> Option<Extent> {
        if size == 0 || size > S || E && size != S {
            return None;
        }
        let i = if F {
            self.free.first()?
        } else {
            self.free.indices(0..=usize::MAX).next()?
        };
        self.free.set(i, false);
        Some(Extent {
            start: i * S,
            len: S,
        })
    }
    fn put(&mut self, b: Extent) -> Result<(), Extent> {
        let i = b.start / S;
        if b.len != S || b.start % S != 0 || self.free.contains(i) || !self.free.set(i, true) {
            return Err(b);
        }
        Ok(())
    }
}
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
enum Node {
    Free,
    Split,
    Used,
}
/// A standalone binary tree with one occupied-subtree bit per node.
/// Only move-only allocation tokens may be returned to this book.
pub struct Buddy<const BYTES: usize> {
    bits: [u8; BYTES],
    unit: usize,
    capacity: usize,
}
impl<const B: usize> Buddy<B> {
    pub const fn new(unit: usize, leaves: usize) -> Self {
        assert!(unit.is_power_of_two() && leaves.is_power_of_two() && leaves.div_ceil(4) <= B);
        Self {
            bits: [0; B],
            unit,
            capacity: match unit.checked_mul(leaves) {
                Some(n) => n,
                None => panic!("buddy capacity overflow"),
            },
        }
    }
    fn status(&self, i: usize, len: usize) -> Node {
        if !self.busy(i) {
            Node::Free
        } else if len > self.unit && (self.busy(i * 2) || self.busy(i * 2 + 1)) {
            Node::Split
        } else {
            Node::Used
        }
    }
    fn inspect(&self, mut visit: impl FnMut(usize, usize, Node)) {
        let mut i = 1usize;
        loop {
            let len = self.capacity >> i.ilog2();
            let state = self.status(i, len);
            visit((i - (1 << i.ilog2())) * len, len, state);
            if state == Node::Split {
                i *= 2;
                continue;
            }
            while i > 1 && i % 2 == 1 {
                i /= 2
            }
            if i == 1 {
                break;
            }
            i += 1;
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
    // Prefer a free node of the requested order, then split the smallest
    // larger node. DFS visits equal-order candidates in address order.
    fn reserve(&mut self, want: usize) -> Option<usize> {
        let mut best = None;
        self.inspect(|offset, span, state| {
            if state == Node::Free && span >= want && best.is_none_or(|(n, _)| span < n) {
                best = Some((span, offset))
            }
        });
        let (_, start) = best?;
        let mut i = self.capacity / want + start / want;
        while i != 0 {
            self.mark(i, true);
            i /= 2
        }
        Some(start)
    }
}
impl<const B: usize> Book for Buddy<B> {
    fn take(&mut self, size: usize) -> Option<Extent> {
        if size == 0 || size > self.capacity {
            return None;
        }
        let len = size.max(self.unit).next_power_of_two();
        Some(Extent {
            start: self.reserve(len)?,
            len,
        })
    }
    fn put(&mut self, b: Extent) -> Result<(), Extent> {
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
