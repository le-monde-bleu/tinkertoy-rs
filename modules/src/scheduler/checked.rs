//! Optional single-level checked admission. The ledger, not the provider, commits.
use super::Fits;
use core::sync::atomic::{AtomicU32, Ordering::Relaxed};

/// One source per scheduling domain. Identities never wrap or alias another source.
#[derive(Default)]
pub struct Domain(AtomicU32);
impl Domain {
    pub const fn new() -> Self {
        Self(AtomicU32::new(0))
    }
}
#[derive(Clone, Copy)]
pub struct Member<'a> {
    domain: &'a Domain,
    serial: u32,
    slot: usize,
}
impl Member<'_> {
    pub fn slot(self) -> usize {
        self.slot
    }
}
impl PartialEq for Member<'_> {
    fn eq(&self, b: &Self) -> bool {
        core::ptr::eq(self.domain, b.domain) && self.serial == b.serial && self.slot == b.slot
    }
}
impl Eq for Member<'_> {}
#[derive(Debug, PartialEq, Eq)]
pub enum Reject {
    Invalid,
    Full,
    Storage,
    Exhausted,
}

/// Q must support independent value snapshots. Ordering here is FIFO; the policy
/// may propose any current member. C bounds membership, N bounds slot indices.
pub struct Checked<'a, Q, const N: usize, const C: usize> {
    domain: &'a Domain,
    order: [Member<'a>; C],
    len: usize,
    queue: Q,
}
impl<'a, Q: Fits<N, 1> + Copy + Default, const N: usize, const C: usize> Checked<'a, Q, N, C> {
    pub fn new(domain: &'a Domain) -> Self {
        const {
            assert!(C > 0 && C <= N);
        }
        Self {
            domain,
            order: [Member {
                domain,
                serial: 0,
                slot: 0,
            }; C],
            len: 0,
            queue: Q::default(),
        }
    }
    pub fn members(&self) -> &[Member<'a>] {
        &self.order[..self.len]
    }
    pub fn choose(
        &self,
        policy: impl FnOnce(&[Member<'a>]) -> Option<Member<'a>>,
    ) -> Result<Member<'a>, Reject> {
        policy(self.members())
            .filter(|m| self.members().contains(m))
            .ok_or(Reject::Invalid)
    }
    pub fn admit(&mut self, slot: usize) -> Result<Member<'a>, Reject> {
        if slot >= N || self.members().iter().any(|m| m.slot == slot) {
            return Err(Reject::Invalid);
        }
        if self.len == C {
            return Err(Reject::Full);
        }
        // Burn the serial even on refusal. Never reuse an identity.
        let serial = self
            .domain
            .0
            .fetch_update(Relaxed, Relaxed, |i| i.checked_add(1))
            .map_err(|_| Reject::Exhausted)?;
        let member = Member {
            domain: self.domain,
            serial,
            slot,
        };
        self.change(None, Some(member))?;
        Ok(member)
    }
    pub fn withdraw(&mut self, m: Member<'a>) -> Result<(), Reject> {
        self.change(Some(m), None)
    }
    pub fn rotate(&mut self, m: Member<'a>) -> Result<(), Reject> {
        self.change(Some(m), Some(m))
    }
    fn change(
        &mut self,
        remove: Option<Member<'a>>,
        insert: Option<Member<'a>>,
    ) -> Result<(), Reject> {
        let mut len = self.len;
        let mut order = self.order;
        let mut draft = self.queue;
        if let Some(m) = remove {
            let i = self
                .members()
                .iter()
                .position(|v| *v == m)
                .ok_or(Reject::Invalid)?;
            draft.remove(0, m.slot);
            order.copy_within(i + 1..len, i);
            len -= 1;
        }
        if let Some(m) = insert {
            draft.push(0, m.slot, |_, _, _| false);
            order[len] = m;
            len += 1;
        }
        // Destructively inspect a second snapshot. Never follow an unchecked ID.
        let mut probe = draft;
        for m in &order[..len] {
            if probe.top() != Some((0, m.slot)) {
                return Err(Reject::Storage);
            }
            probe.remove(0, m.slot);
        }
        if probe.top().is_some() {
            return Err(Reject::Storage);
        }
        self.queue = draft;
        self.order = order;
        self.len = len;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn serial_never_wraps() {
        let d = Domain(AtomicU32::new(u32::MAX - 1));
        let mut q = Checked::<crate::scheduler::assembly::Fifo<2>, 2, 2>::new(&d);
        let last = q.admit(0).unwrap();
        assert_eq!(q.admit(1).err(), Some(Reject::Exhausted));
        assert!(q.members() == [last]);
    }
}
