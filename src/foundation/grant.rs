//! A single authority for a small aligned arena. Policies see only occupied ranges.
use core::marker::PhantomData;
pub const UNIT: usize = 8;
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Candidate {
    pub start: usize,
    pub length: usize,
}
pub struct View<'a> {
    limit: usize,
    ranges: &'a [(u16, u16)],
}
impl View<'_> {
    pub fn capacity(&self) -> usize {
        self.limit
    }
    pub fn occupied(&self) -> impl Iterator<Item = Candidate> + '_ {
        self.ranges.iter().map(|&(a, n)| Candidate {
            start: a as usize,
            length: n as usize,
        })
    }
}
pub trait Placement {
    /// Return a suggestion. Global heap providers must also be bounded and non-unwinding.
    fn suggest(view: View<'_>, rounded: usize) -> Option<Candidate>;
}
/// Offset accounting only. No operation on a caller-created table confers access to storage.
pub struct Ledger<const N: usize> {
    limit: u16,
    count: u16,
    ranges: [(u16, u16); N],
}
impl<const N: usize> Ledger<N> {
    pub const fn new(limit: usize) -> Self {
        assert!(
            limit > 0 && limit <= u16::MAX as usize && limit % UNIT == 0 && N <= u16::MAX as usize
        );
        Self {
            limit: limit as u16,
            count: 0,
            ranges: [(0, 0); N],
        }
    }
    pub fn view(&self) -> View<'_> {
        View {
            limit: self.limit as usize,
            ranges: &self.ranges[..self.count as usize],
        }
    }
    pub fn reserve<P: Placement>(&mut self, bytes: usize, align: usize) -> Option<Candidate> {
        let n = self.count as usize;
        if n == N
            || bytes == 0
            || bytes > self.limit as usize
            || !align.is_power_of_two()
            || align > UNIT
        {
            return None;
        }
        let need = bytes.next_multiple_of(UNIT);
        let c = P::suggest(self.view(), need)?;
        let end = c.start.checked_add(c.length)?;
        if c.start % UNIT != 0
            || c.length % UNIT != 0
            || c.length < need
            || end > self.limit as usize
        {
            return None;
        }
        let mut i = 0;
        while i < n {
            let (a, len) = self.ranges[i];
            if end <= a as usize {
                break;
            }
            if c.start < a as usize + len as usize {
                return None;
            }
            i += 1;
        }
        // No policy calls or fallible operations after this point.
        self.ranges.copy_within(i..n, i + 1);
        self.ranges[i] = (c.start as u16, c.length as u16);
        self.count += 1;
        Some(c)
    }
    /// Numerical bookkeeping. The owner of a raw arena checks provenance at its ABI.
    pub fn remove(&mut self, start: usize) -> Option<usize> {
        let n = self.count as usize;
        let i = self.ranges[..n]
            .iter()
            .position(|&(s, _)| s as usize == start)?;
        let len = self.ranges[i].1;
        self.ranges.copy_within(i + 1..n, i);
        self.count -= 1;
        Some(len as usize)
    }
}
type Brand<'id> = PhantomData<fn(&'id ()) -> &'id ()>;
/// Private, non-copyable token. Forgetting a token leaves its range occupied.
pub struct Grant<'id> {
    slot: Candidate,
    brand: Brand<'id>,
}
pub struct Pool<'id, 'mem, const N: usize> {
    storage: &'mem mut [u8],
    book: Ledger<N>,
    brand: Brand<'id>,
}
/// Each invocation introduces a fresh invariant lifetime, including nested pools.
pub fn with_pool<const N: usize, R>(
    storage: &mut [u8],
    run: impl for<'id> FnOnce(Pool<'id, '_, N>) -> R,
) -> Option<R> {
    let len = storage.len();
    if len == 0
        || len > u16::MAX as usize
        || len % UNIT != 0
        || storage.as_ptr() as usize % UNIT != 0
    {
        return None;
    }
    Some(run(Pool {
        storage,
        book: Ledger::new(len),
        brand: PhantomData,
    }))
}
impl<'id, const N: usize> Pool<'id, '_, N> {
    pub fn allocate<P: Placement>(&mut self, bytes: usize, align: usize) -> Option<Grant<'id>> {
        Some(Grant {
            slot: self.book.reserve::<P>(bytes, align)?,
            brand: PhantomData,
        })
    }
    pub fn bytes(&mut self, g: &Grant<'id>) -> &mut [u8] {
        &mut self.storage[g.slot.start..g.slot.start + g.slot.length]
    }
    pub fn release(&mut self, g: Grant<'id>) {
        assert_eq!(self.book.remove(g.slot.start), Some(g.slot.length))
    }
}
