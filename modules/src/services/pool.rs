//! Permanent receivers. Each slot has a non-wrapping sequence of single-use grants.
use core::{
    marker::PhantomData,
    ptr,
    sync::atomic::{
        AtomicU32, AtomicU8,
        Ordering::{Acquire, Relaxed, Release},
    },
};

pub(super) enum Progress {
    Open,
    Sealed,
    Published,
    Discarded,
}
const FREE: u32 = 1;
const REQUEST: u32 = 2;
const WRITING: u32 = 3;
const READY: u32 = 4;
const STEP: u32 = 4;
struct Slot<D, const N: usize> {
    state: AtomicU32,
    data: [AtomicU8; N],
    domain: PhantomData<fn() -> D>,
}
/// Keep the owner private. Only it may bind a receiver or grant a writer.
pub struct Pool<D, const S: usize, const N: usize>([Slot<D, N>; S]);
/// A scoped read lease. References to the atomic cells never leave this module.
pub struct FrameView<'v, const N: usize>(&'v [AtomicU8; N]);
impl<const N: usize> FrameView<'_, N> {
    pub fn get(&self, index: usize) -> Option<u8> {
        self.0.get(index).map(|b| b.load(Relaxed))
    }
}
pub struct Receiver<'a, D, const N: usize>(&'a Slot<D, N>);
#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Busy,
    Exhausted,
}
pub struct Ticket<'a, D, const N: usize>(&'a Slot<D, N>, u32);
impl<D, const N: usize> Copy for Ticket<'_, D, N> {}
impl<D, const N: usize> Clone for Ticket<'_, D, N> {
    fn clone(&self) -> Self {
        *self
    }
}
impl<'a, D, const N: usize> Ticket<'a, D, N> {
    pub(super) fn identity(self) -> &'a AtomicU32 {
        &self.0.state
    }
    pub(super) fn progress(self) -> Progress {
        match self.0.state.load(Acquire) {
            u32::MAX => Progress::Sealed,
            x if x == self.1 + READY => Progress::Published,
            x if x == self.1 + STEP + FREE => Progress::Discarded,
            _ => Progress::Open,
        }
    }
    pub fn sequence(self) -> u32 {
        self.1
    }
}
/// Full but still private. Dropping this receipt leaves the slot isolated.
pub struct Complete<'a, D, const N: usize>(Ticket<'a, D, N>);
impl<D, const N: usize> Complete<'_, D, N> {
    // Only while the owner pins this generation. The largest admitted
    // sequence is MAX-7, and even its successor FREE is only MAX-2.
    pub(super) fn mark_sealed(&self) {
        self.0.identity().store(u32::MAX, Release)
    }
    pub fn publish(self) {
        self.0 .0.state.store(self.0 .1 + READY, Release);
    }
}
pub struct Writer<'a, D, const N: usize> {
    ticket: Ticket<'a, D, N>,
    used: usize,
}

impl<D, const S: usize, const N: usize> Pool<D, S, N> {
    pub const fn new() -> Self {
        const { assert!(N > 0 && S > 0, "empty pool") }
        Self(
            [const {
                Slot {
                    state: AtomicU32::new(0),
                    data: [const { AtomicU8::new(0) }; N],
                    domain: PhantomData,
                }
            }; S],
        )
    }
    pub fn attach(&self, index: usize) -> Option<Receiver<'_, D, N>> {
        let slot = self.0.get(index)?;
        slot.state
            .compare_exchange(0, FREE, Acquire, Relaxed)
            .ok()?;
        Some(Receiver(slot))
    }
    /// The owner selects index from its authenticated caller, never from the payload.
    pub fn grant(&self, index: usize, seq: u32) -> Option<Writer<'_, D, N>> {
        let slot = self.0.get(index)?;
        if seq % STEP != 0 || seq.checked_add(STEP + FREE).is_none() {
            return None;
        }
        slot.state
            .compare_exchange(seq + REQUEST, seq + WRITING, Acquire, Relaxed)
            .ok()?;
        Some(Writer {
            ticket: Ticket(slot, seq),
            used: 0,
        })
    }
}
impl<D, const S: usize, const N: usize> Default for Pool<D, S, N> {
    fn default() -> Self {
        Self::new()
    }
}

impl<'a, D, const N: usize> Receiver<'a, D, N> {
    pub fn request(&mut self) -> Result<Ticket<'a, D, N>, Error> {
        self.request_bounded(u32::MAX)
    }
    pub(super) fn request_bounded(&mut self, limit: u32) -> Result<Ticket<'a, D, N>, Error> {
        // Only this unique receiver can leave FREE. No replacement after drop.
        let state = self.0.state.load(Relaxed);
        if state % STEP != FREE {
            return Err(Error::Busy);
        }
        if (state - FREE) / STEP >= limit {
            return Err(Error::Exhausted);
        }
        state.checked_add(STEP).ok_or(Error::Exhausted)?;
        self.0.state.store(state + 1, Release);
        Ok(Ticket(self.0, state - FREE))
    }
    pub fn take(&mut self, t: Ticket<'_, D, N>) -> Option<[u8; N]> {
        self.with_frame(t, |view| core::array::from_fn(|i| view.0[i].load(Relaxed)))
    }
    /// The return value cannot borrow the view. Keep READY throughout the call.
    /// If the callback unwinds, the slot remains occupied and can be retried.
    pub fn with_frame<R>(
        &mut self,
        t: Ticket<'_, D, N>,
        read: impl for<'v> FnOnce(FrameView<'v, N>) -> R,
    ) -> Option<R> {
        // Slot address also distinguishes two live pools with the same domain.
        if !ptr::eq(self.0, t.0) || self.0.state.load(Acquire) != t.1 + READY {
            return None;
        }
        let result = read(FrameView(&self.0.data));
        self.0.state.store(t.1 + STEP + FREE, Release);
        Some(result)
    }
}
impl<'a, D, const N: usize> Writer<'a, D, N> {
    // A private Channel may return a partial loan without exposing its bytes.
    pub(super) fn discard(self) {
        let Ticket(slot, k) = self.ticket;
        slot.state.store(k + STEP + FREE, Release);
    }
    pub fn push(&mut self, b: u8) -> bool {
        let Some(cell) = self.ticket.0.data.get(self.used) else {
            return false;
        };
        cell.store(b, Relaxed);
        self.used += 1;
        true
    }
    /// On failure the caller retains exclusive write access. Drop never publishes.
    pub fn finish(self) -> Result<Complete<'a, D, N>, Self> {
        if self.used != N {
            return Err(self);
        }
        Ok(Complete(self.ticket))
    }
    /// One-shot path for synchronous producers.
    pub fn publish(self) -> Result<(), Self> {
        self.finish().map(Complete::publish)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn no_wrap() {
        let p = Pool::<(), 1, 1>::new();
        let mut r = p.attach(0).unwrap();
        p.0[0].state.store(u32::MAX - 6, Relaxed);
        let t = r.request().unwrap();
        let mut w = p.grant(0, t.sequence()).unwrap();
        assert!(w.push(9));
        let done = w.finish().ok().unwrap();
        done.mark_sealed();
        assert!(matches!(t.progress(), Progress::Sealed));
        assert!(r.take(t).is_none() && p.grant(0, t.sequence()).is_none());
        done.publish();
        assert_eq!(r.take(t), Some([9]));
        assert_eq!(r.request().err(), Some(Error::Exhausted));
        assert!(p.grant(0, u32::MAX - 3).is_none());
    }
}
