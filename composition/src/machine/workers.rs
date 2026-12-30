//! Opt-in, single-core worker slots. Slot zero is the permanent supervisor.
//! The owner must start with DEFER_WORKERS and route all lifetime changes here.
use super::Action;
use core::mem::ManuallyDrop;
use tt_modules::scheduler::{
    checked::{Checked, Domain, Member, Reject},
    Fits,
};
use tt_startup::FrameCommit;

// A lost controller must not implicitly free a potentially live guard.
enum Phase<'a> {
    Reserved,
    Initialized,
    Published(Member<'a>),
    Retired(Member<'a>),
    Quiescent(Member<'a>),
}

struct Slot<'a, B> {
    phase: Phase<'a>,
    block: ManuallyDrop<B>,
}

/// B may be an allocator guard or a static reservation. No physical address is supplied.
pub struct Workers<'a, B, Q, const N: usize, const C: usize> {
    slots: [Option<Slot<'a, B>>; N],
    ready: Checked<'a, Q, N, C>,
}
impl<'a, B, Q: Fits<N, 1> + Copy + Default, const N: usize, const C: usize>
    Workers<'a, B, Q, N, C>
{
    pub fn new(domain: &'a Domain) -> Self {
        Self {
            slots: [const { None }; N],
            ready: Checked::new(domain),
        }
    }

    /// Install the frame without scheduling it. Rejection returns the original guard.
    pub fn reserve(&mut self, slot: usize, block: B) -> Result<Action, B> {
        if slot == 0 || slot >= N || self.slots[slot].is_some() {
            return Err(block);
        }
        self.slots[slot] = Some(Slot {
            phase: Phase::Reserved,
            block: ManuallyDrop::new(block),
        });
        Ok(Action::Restart {
            slot,
            next: 0,
            result: 0,
        })
    }

    /// Only the installed machine can supply a live receipt.
    pub fn committed(&mut self, proof: FrameCommit<'_>) -> bool {
        self.observe(proof.slot(), proof.initialized())
    }
    fn observe(&mut self, slot: usize, initialized: bool) -> bool {
        let Some(Some(entry)) = self.slots.get_mut(slot) else {
            return false;
        };
        entry.phase = match (&entry.phase, initialized) {
            (Phase::Reserved, true) => Phase::Initialized,
            (Phase::Retired(m), false) => Phase::Quiescent(*m),
            _ => return false,
        };
        true
    }
    pub fn publish(&mut self, slot: usize) -> Result<Member<'a>, Reject> {
        let entry = self
            .slots
            .get_mut(slot)
            .and_then(Option::as_mut)
            .ok_or(Reject::Invalid)?;
        if !matches!(entry.phase, Phase::Initialized) {
            return Err(Reject::Invalid);
        }
        let m = self.ready.admit(slot)?;
        entry.phase = Phase::Published(m);
        Ok(m)
    }
    pub fn choose(
        &self,
        pick: impl FnOnce(&[Member<'a>]) -> Option<Member<'a>>,
    ) -> Result<Member<'a>, Reject> {
        self.ready.choose(pick)
    }
    /// A save or restore may only be requested for this exact published instance.
    pub fn live(&self, m: Member<'a>) -> bool {
        matches!(self.slots.get(m.slot()),Some(Some(Slot{phase:Phase::Published(x),..})) if *x==m)
    }
    /// The caller is the authoritative Context.current. A suspended worker is discarded.
    pub fn retire(&mut self, m: Member<'a>, current: usize) -> Result<Action, Reject> {
        if !self.live(m) || (current != m.slot() && current != 0) {
            return Err(Reject::Invalid);
        }
        self.ready.withdraw(m)?;
        self.slots[m.slot()].as_mut().unwrap().phase = Phase::Retired(m);
        Ok(if current == 0 {
            Action::Discard {
                slot: m.slot(),
                next: 0,
            }
        } else {
            Action::Retire(0)
        })
    }
    pub fn reclaim(&mut self, m: Member<'a>) -> Option<B> {
        let entry = self.slots.get_mut(m.slot())?;
        if !matches!(entry.as_ref()?.phase,Phase::Quiescent(x) if x==m) {
            return None;
        }
        Some(ManuallyDrop::into_inner(entry.take()?.block))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tt_modules::{
        memory::{Allocate, Allocator, Exact, FreeList},
        scheduler::assembly::Fifo,
    };

    #[test]
    fn last_save_must_precede_release() {
        let d = Domain::new();
        let book = Allocator::<_, Exact>::new(FreeList::<1>::new(64));
        let mut w = Workers::<_, Fifo<2>, 2, 1>::new(&d);
        let mut old = None;
        let mut saved = None;
        for _ in 0..2 {
            let guard = book.allocate(64).unwrap();
            assert_eq!(guard.offset(), 0);
            assert!(w.reserve(1, guard).is_ok());
            assert!(w.publish(1).is_err() && !w.observe(1, false));
            assert!(w.observe(1, true));
            let m = w.publish(1).unwrap();
            assert!(w.publish(1).is_err());
            if let Some(previous) = old {
                assert!(!w.live(previous) && w.reclaim(previous).is_none());
                assert!(w.retire(previous, 1).is_err());
                assert!(w.choose(|_| Some(previous)).is_err());
            }
            assert!(w.retire(m, 2).is_err() && w.live(m));
            // A final save has begun but has not finished.
            assert!(saved.replace(m).is_none());
            assert!(matches!(w.retire(m, 1), Ok(Action::Retire(0))));
            assert!(!w.live(m) && w.retire(m, 1).is_err());
            assert!(!w.observe(1, true));
            assert!(w.reclaim(m).is_none() && book.allocate(64).is_none());
            // Model the private machine transition AFTER the outstanding save.
            assert!(saved.take() == Some(m));
            assert!(w.observe(1, false) && !w.observe(1, false));
            assert!(book.free(w.reclaim(m).unwrap()).is_ok());
            assert!(w.reclaim(m).is_none());
            old = Some(m);
        }
    }

    #[test]
    fn missing_receipt_isolation_and_publication_retry() {
        let d = Domain::new();
        let book = Allocator::<_, Exact>::new(FreeList::<2>::new(128));
        {
            let mut w = Workers::<_, Fifo<3>, 3, 1>::new(&d);
            for i in 1..=2 {
                assert!(w.reserve(i, book.allocate(64).unwrap()).is_ok() && w.observe(i, true));
            }
            let first = w.publish(1).unwrap();
            assert_eq!(w.publish(2).err(), Some(Reject::Full));
            assert!(w.retire(first, 0).is_ok());
            let second = w.publish(2).unwrap();
            assert!(w.live(second) && w.reclaim(first).is_none());
        }
        assert!(book.allocate(64).is_none());
    }
}
