#![no_std]
#![forbid(unsafe_code)]
//! A downstream implementation with no dependency on the standard event engine.
use core::num::NonZeroUsize;
use tt_interfaces::{modules::*, Id};
use tt_memory::heap::{StackPool, HEADER};

pub trait Order {
    fn ahead(a: Id, b: Id) -> bool;
}
pub struct Priority;
impl Order for Priority {
    fn ahead(a: Id, b: Id) -> bool {
        a.0 > b.0
    }
}
pub struct Arrival;
impl Order for Arrival {
    fn ahead(_: Id, _: Id) -> bool {
        false
    }
}

/// Unsorted waiting slots. Scan at completion, retaining ties in arrival order.
pub struct Scan<P, const PREEMPT: bool> {
    active: [Id; 4],
    parents: [usize; 4],
    depth: usize,
    waiting: [Id; 4],
    len: usize,
    policy: core::marker::PhantomData<P>,
}
impl<P, const B: bool> Default for Scan<P, B> {
    fn default() -> Self {
        Self {
            active: [Id(0); 4],
            parents: [0; 4],
            depth: 0,
            waiting: [Id(0); 4],
            len: 0,
            policy: core::marker::PhantomData,
        }
    }
}
impl<P: Order, const B: bool> Scan<P, B> {
    fn runnable(&self, id: Id) -> bool {
        self.depth == 0 || (B && P::ahead(id, self.active[self.depth - 1]))
    }
}
impl<P: Order, const B: bool> Scheduler<4> for Scan<P, B> {
    fn busy(&self, id: Id) -> bool {
        self.active[..self.depth].contains(&id) || self.waiting[..self.len].contains(&id)
    }
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        if !(1..=3).contains(&id.0) || self.depth == 4 {
            return Err(id);
        }
        if !self.runnable(id) {
            if self.len == 4 {
                return Err(id);
            }
            self.waiting[self.len] = id;
            self.len += 1;
            return Ok(None);
        }
        self.active[self.depth] = id;
        self.parents[self.depth] = sp;
        self.depth += 1;
        Ok(Some(id))
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        self.depth = self.depth.checked_sub(1)?;
        let parent = self.parents[self.depth];
        let mut best = 0;
        for i in 1..self.len {
            if P::ahead(self.waiting[i], self.waiting[best]) {
                best = i
            }
        }
        if self.len == 0 || !self.runnable(self.waiting[best]) {
            return Some((parent, None));
        }
        let id = self.waiting[best];
        // Bounds are the same four physical slots for every queue length.
        for i in 1..4 {
            if i > best && i < self.len {
                self.waiting[i - 1] = self.waiting[i];
            }
        }
        self.len -= 1;
        self.active[self.depth] = id;
        self.depth += 1;
        Some((parent, Some(id)))
    }
}

pub struct Slots<const N: usize>([Option<NonZeroUsize>; N]);
impl<const N: usize> Table<N> for Slots<N> {
    fn new(entries: [usize; N]) -> Self {
        const {
            assert!(N > 0 && N <= 256);
        }
        assert_ne!(entries[0], 0);
        Self(entries.map(NonZeroUsize::new))
    }
    fn lookup(&self, id: Id) -> Option<usize> {
        self.0.get(id.0 as usize)?.map(NonZeroUsize::get)
    }
    fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        if id.0 == 0 || entry == 0 {
            return Err(RegisterError::Invalid);
        }
        *self
            .0
            .get_mut(id.0 as usize)
            .ok_or(RegisterError::Invalid)? = NonZeroUsize::new(entry);
        Ok(())
    }
    fn unregister(&mut self, id: Id, busy: impl FnOnce(Id) -> bool) -> Result<(), RegisterError> {
        if id.0 == 0 {
            return Err(RegisterError::Invalid);
        }
        self.lookup(id).ok_or(RegisterError::Missing)?;
        if busy(id) {
            return Err(RegisterError::Busy);
        }
        self.0[id.0 as usize] = None;
        Ok(())
    }
}

/// Cache busy slots. Clear a bit only when the last duplicate leaves.
pub struct Counted<S, R> {
    mask: u8,
    table: R,
    run: S,
}
impl<S: Scheduler<4>, R: Table<4>> Controller<4> for Counted<S, R> {
    fn new(entries: [usize; 4]) -> Self {
        Self {
            mask: 0,
            table: R::new(entries),
            run: S::default(),
        }
    }
    fn entry(&self, id: Id) -> Option<usize> {
        self.table.lookup(id)
    }
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.table.register(id, entry)
    }
    fn busy(&self, id: Id) -> bool {
        id.0 < 4 && self.mask & (1 << id.0) != 0
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        let busy = self.busy(id);
        self.table.unregister(id, |_| busy)
    }
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        self.entry(id).ok_or(id)?;
        if id.0 >= 4 {
            return Err(id);
        }
        let result = self.run.post(id, sp)?;
        self.mask |= 1 << id.0;
        Ok(result)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        let result = self.run.complete()?;
        for i in 1..4 {
            if self.busy(Id(i)) && !self.run.busy(Id(i)) {
                self.mask &= !(1 << i)
            }
        }
        Some(result)
    }
}

/// Resolve the posted entry before enqueue, consulting the table again on resume.
pub struct Eager;
impl<const N: usize> Dispatcher<N> for Eager {
    fn post<C: Controller<N>>(c: &mut C, id: Id, sp: usize) -> Result<Option<usize>, Id> {
        let entry = c.entry(id).ok_or(id)?;
        match c.post(id, sp)? {
            Some(k) if k == id => Ok(Some(entry)),
            Some(k) => Ok(Some(Self::resume(c, k))),
            None => Ok(None),
        }
    }
    fn resume<C: Controller<N>>(c: &C, id: Id) -> usize {
        c.entry(id).expect("missing sibling")
    }
}

/// Fixed blocks with one ownership bit per slot. Preserve the image stack ABI.
pub struct Bitmap<'a, const SIZE: usize> {
    arena: &'a mut [u8],
    free: u32,
}
pub struct Ticket<'a, const SIZE: usize> {
    owner: usize,
    offset: usize,
    _borrow: core::marker::PhantomData<&'a mut [u8]>,
}
impl<'a, const SIZE: usize> StackPool<'a, SIZE> for Bitmap<'a, SIZE> {
    type Ticket = Ticket<'a, SIZE>;
    fn open(arena: &'a mut [u8]) -> Option<Self> {
        const {
            assert!(SIZE > 0 && SIZE % 8 == 0 && SIZE <= usize::MAX - HEADER);
        }
        let n = arena.len() / (HEADER + SIZE);
        if !(1..=32).contains(&n) || arena.as_ptr() as usize % 8 != 0 {
            return None;
        }
        Some(Self {
            arena,
            free: u32::MAX >> (32 - n),
        })
    }
    fn reserve(&mut self) -> Option<Self::Ticket> {
        if self.free == 0 {
            return None;
        }
        let i = self.free.trailing_zeros() as usize;
        self.free &= self.free - 1;
        Some(Ticket {
            owner: self.arena.as_ptr() as usize,
            offset: i * (HEADER + SIZE) + HEADER,
            _borrow: core::marker::PhantomData,
        })
    }
    fn offset(t: &Self::Ticket) -> usize {
        t.offset
    }
    fn release(&mut self, t: Self::Ticket) -> Result<(), Self::Ticket> {
        let bit = 1u32 << ((t.offset - HEADER) / (SIZE + HEADER));
        if t.owner != self.arena.as_ptr() as usize || self.free & bit != 0 {
            return Err(t);
        }
        self.free |= bit;
        Ok(())
    }
}
