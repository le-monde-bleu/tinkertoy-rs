//! ARM32 FreeListAllocator layout. Free links are byte offsets so host tests
//! and ARM use exactly the same 16-byte headers. Never exposes metadata as data.
use crate::memory::Aligner;
use core::marker::PhantomData;
pub const HEADER: usize = 16;
const END: u32 = u32::MAX;
const FREE: u32 = 0x46524545;
const USED: u32 = 0x55534544;
const FIRE: u32 = 0x46495245;
const WOLF: u32 = 0x574f4c46;
#[derive(Debug)]
pub struct Region<'a> {
    owner: usize,
    start: usize,
    borrow: PhantomData<&'a mut [u8]>,
}
impl Region<'_> {
    pub fn offset(&self) -> usize {
        self.start
    }
}
pub struct Heap<'a, A> {
    data: &'a mut [u8],
    first: u32,
    alignment: PhantomData<A>,
}
impl<'a, A: Aligner> Heap<'a, A> {
    pub fn new_aligned(data: &'a mut [u8]) -> Option<Self> {
        let addr = data.as_ptr() as usize;
        let skip = A::size(addr)?.checked_sub(addr)?;
        Self::new(data.get_mut(skip..)?)
    }
    pub fn new(data: &'a mut [u8]) -> Option<Self> {
        if data.len() <= HEADER || data.len() >= END as usize || A::size(HEADER) != Some(HEADER) {
            return None;
        }
        let mut h = Self {
            data,
            first: 0,
            alignment: PhantomData,
        };
        h.header(0, END, END, h.data.len() - HEADER, FREE);
        Some(h)
    }
    fn word(&self, i: usize) -> u32 {
        u32::from_le_bytes(self.data[i..i + 4].try_into().unwrap())
    }
    fn write(&mut self, i: usize, v: u32) {
        self.data[i..i + 4].copy_from_slice(&v.to_le_bytes())
    }
    fn header(&mut self, i: usize, prev: u32, next: u32, size: usize, tag: u32) {
        self.write(i, prev);
        self.write(i + 4, next);
        self.write(i + 8, size as u32);
        self.write(i + 12, tag)
    }
    fn link(&mut self, prev: u32, next: u32) {
        if prev == END {
            self.first = next
        } else {
            self.write(prev as usize + 4, next)
        }
        if next != END {
            self.write(next as usize, prev)
        }
    }
    fn get_free(&self, n: usize) -> Option<usize> {
        let mut p = self.first;
        while p != END {
            let i = p as usize;
            if self.word(i + 8) as usize >= n {
                return Some(i);
            }
            p = self.word(i + 4);
        }
        None
    }
    fn mark_used(&mut self, i: usize, n: usize) {
        let (prev, next, capacity) = (self.word(i), self.word(i + 4), self.word(i + 8) as usize);
        let used = if capacity - n > HEADER {
            let tail = i + HEADER + n;
            self.header(tail, prev, next, capacity - n - HEADER, FREE);
            self.link(prev, tail as u32);
            self.link(tail as u32, next);
            n
        } else {
            self.link(prev, next);
            capacity
        };
        self.header(i, FIRE, WOLF, used, USED)
    }
    fn block_to_region(&self, i: usize) -> Region<'a> {
        Region {
            owner: self.data.as_ptr() as usize,
            start: i + HEADER,
            borrow: PhantomData,
        }
    }
    fn region_to_block(&self, b: &Region<'a>) -> Option<usize> {
        if b.owner != self.data.as_ptr() as usize {
            return None;
        }
        let i = b.start - HEADER;
        (self.word(i) == FIRE && self.word(i + 4) == WOLF && self.word(i + 12) == USED).then_some(i)
    }
    fn mark_free(&mut self, i: usize) {
        self.write(i + 12, FREE)
    }
    fn put_free(&mut self, i: usize) {
        let (mut prev, mut next) = (END, self.first);
        while next < (i as u32) {
            prev = next;
            next = self.word(next as usize + 4)
        }
        self.link(prev, i as u32);
        self.link(i as u32, next);
        if next != END {
            self.merge(i, next as usize)
        }
        if prev != END {
            self.merge(prev as usize, i)
        }
    }
    fn merge(&mut self, left: usize, right: usize) {
        if left + HEADER + self.word(left + 8) as usize == right {
            self.write(left + 8, (right - left) as u32 + self.word(right + 8));
            self.link(left as u32, self.word(right + 4))
        }
    }
    pub fn allocate(&mut self, size: usize) -> Option<Region<'a>> {
        let n = A::size(size)?;
        if n == 0 {
            return None;
        }
        self.allocate_aligned(n)
    }
    fn allocate_aligned(&mut self, n: usize) -> Option<Region<'a>> {
        let i = self.get_free(n)?;
        self.mark_used(i, n);
        Some(self.block_to_region(i))
    }
    pub fn bytes(&mut self, b: &Region<'a>) -> Option<&mut [u8]> {
        let i = self.region_to_block(b)?;
        let end = b.start + self.word(i + 8) as usize;
        self.data.get_mut(b.start..end)
    }
    pub fn free(&mut self, b: Region<'a>) -> Result<(), Region<'a>> {
        let Some(i) = self.region_to_block(&b) else {
            return Err(b);
        };
        self.mark_free(i);
        self.put_free(i);
        Ok(())
    }
}

impl<'a, const A: usize> Heap<'a, crate::memory::Constant<A>> {
    /// Exact aligned requests avoid rounding. Capacity is still dynamic.
    pub fn allocate_fixed<const SIZE: usize>(&mut self) -> Option<Region<'a>> {
        const {
            assert!(A > 0 && SIZE > 0 && SIZE % A == 0);
        }
        self.allocate_aligned(SIZE)
    }
}

/// Fixed-size boot stacks. Offsets are relative to the supplied arena.
/// Tickets are consumed on release, and a foreign ticket must be returned.
pub trait StackPool<'a, const SIZE: usize>: Sized {
    type Ticket;
    fn open(arena: &'a mut [u8]) -> Option<Self>;
    fn reserve(&mut self) -> Option<Self::Ticket>;
    fn offset(ticket: &Self::Ticket) -> usize;
    fn release(&mut self, ticket: Self::Ticket) -> Result<(), Self::Ticket>;
    fn initialize<T>(
        &mut self,
        init: impl FnOnce(usize) -> Option<T>,
    ) -> Option<(Self::Ticket, T)> {
        let ticket = self.reserve()?;
        match init(Self::offset(&ticket)) {
            Some(value) => Some((ticket, value)),
            None => {
                assert!(self.release(ticket).is_ok());
                None
            }
        }
    }
}
impl<'a, const SIZE: usize, const A: usize> StackPool<'a, SIZE>
    for Heap<'a, crate::memory::Constant<A>>
{
    type Ticket = Region<'a>;
    fn open(arena: &'a mut [u8]) -> Option<Self> {
        Self::new(arena)
    }
    fn reserve(&mut self) -> Option<Self::Ticket> {
        self.allocate_fixed::<SIZE>()
    }
    fn offset(ticket: &Self::Ticket) -> usize {
        ticket.offset()
    }
    fn release(&mut self, ticket: Self::Ticket) -> Result<(), Self::Ticket> {
        self.free(ticket)
    }
}
