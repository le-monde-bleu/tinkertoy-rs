//! Bounded checks for serialized, fixed-priority round-robin and task stacks.
#![forbid(unsafe_code)]
use core::cell::Cell;
use tinkertoy_rs::{
    memory::{Block, Book},
    scheduler::{Fits, Ready},
};

/// The logical ready order is authoritative. Never use an unchecked proposal as
/// an array index. Once an observation differs, stop calling the provider.
pub struct CheckedReady<Q, const N: usize, const L: usize> {
    inner: Q,
    order: [(usize, usize); N],
    len: usize,
    failed: Cell<bool>,
}
impl<Q: Ready, const N: usize, const L: usize> CheckedReady<Q, N, L> {
    pub fn new(inner: Q) -> Self {
        let s = Self {
            inner,
            order: [(0, 0); N],
            len: 0,
            failed: Cell::new(false),
        };
        s.check();
        s
    }
    pub fn degraded(&self) -> bool {
        self.failed.get()
    }
    fn check(&self) -> Option<(usize, usize)> {
        let expected = self.order[..self.len].first().copied();
        if self.degraded() {
            return expected;
        }
        let proposed = self.inner.top();
        if proposed == expected {
            return proposed;
        }
        self.failed.set(true);
        expected
    }
}
impl<Q: Fits<N, L>, const N: usize, const L: usize> Fits<N, L> for CheckedReady<Q, N, L> {}
impl<Q: Ready, const N: usize, const L: usize> Ready for CheckedReady<Q, N, L> {
    fn top(&self) -> Option<(usize, usize)> {
        self.check()
    }
    fn push(&mut self, l: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        assert!(l < L && id < N && self.len < N);
        assert!(!self.order[..self.len].iter().any(|e| e.1 == id));
        let pos = self.order[..self.len]
            .iter()
            .position(|&(rank, peer)| rank < l || (rank == l && before(l, id, peer)))
            .unwrap_or(self.len);
        self.order.copy_within(pos..self.len, pos + 1);
        self.order[pos] = (l, id);
        self.len += 1;
        if !self.degraded() {
            self.inner.push(l, id, before);
        }
        self.check();
    }
    fn remove(&mut self, l: usize, id: usize) {
        let pos = self.order[..self.len]
            .iter()
            .position(|e| *e == (l, id))
            .expect("remove live membership");
        self.order.copy_within(pos + 1..self.len, pos);
        self.len -= 1;
        if !self.degraded() {
            self.inner.remove(l, id);
        }
        self.check();
    }
}

/// The controller must own this book exclusively. Validate before the frame
/// builder is invoked. Never return an overlapping candidate to an untrusted
/// provider: that could also free an active stack in its private metadata.
pub struct CheckedBook<B, const N: usize> {
    inner: B,
    limit: usize,
    align: usize,
    active: [Option<(usize, usize)>; N],
    quarantine: Option<Block>,
}
impl<B: Book, const N: usize> CheckedBook<B, N> {
    pub fn new(inner: B, limit: usize, align: usize) -> Self {
        assert!(limit > 0 && align.is_power_of_two());
        Self {
            inner,
            limit,
            align,
            active: [None; N],
            quarantine: None,
        }
    }
    pub fn quarantined(&self) -> bool {
        self.quarantine.is_some()
    }
    pub fn live(&self) -> usize {
        self.active.iter().flatten().count()
    }
}
impl<B: Book, const N: usize> Book for CheckedBook<B, N> {
    fn take(&mut self, size: usize) -> Option<Block> {
        if size == 0 || self.quarantined() {
            return None;
        }
        let i = self.active.iter().position(Option::is_none)?;
        let b = self.inner.take(size)?;
        let start = b.offset();
        let end = start.checked_add(b.size());
        if start & (self.align - 1) != 0
            || b.size() < size
            || !end.is_some_and(|e| {
                e <= self.limit
                    && self
                        .active
                        .iter()
                        .flatten()
                        .all(|&(a, z)| e <= a || start >= z)
            })
        {
            self.quarantine = Some(b);
            return None;
        }
        self.active[i] = Some((start, end.unwrap()));
        Some(b)
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        let Some(end) = b.offset().checked_add(b.size()) else {
            return Err(b);
        };
        let Some(i) = self
            .active
            .iter()
            .position(|v| *v == Some((b.offset(), end)))
        else {
            return Err(b);
        };
        // Logical retirement succeeds even if physical reclamation fails.
        // The first refusal permanently closes admission, including after rollback.
        if let Err(retained) = self.inner.put(b) {
            if !self.quarantined() {
                self.quarantine = Some(retained)
            }
        }
        self.active[i] = None;
        Ok(())
    }
}
