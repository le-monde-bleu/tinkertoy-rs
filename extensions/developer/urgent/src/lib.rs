#![no_std]
#![forbid(unsafe_code)]

use tt_interfaces::{modules::Scheduler, Id};

/// Run to completion. Higher slot numbers win at each handoff.
/// One outstanding request per non-idle slot, with explicit rejection.
#[derive(Default)]
pub struct Urgent {
    active: u8,
    waiting: u8,
    parent: usize,
}

impl Scheduler<4> for Urgent {
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        if !(1..=3).contains(&id.0) || self.busy(id) {
            return Err(id);
        }
        if self.active == 0 {
            self.parent = sp;
            self.active = id.0;
            Ok(Some(id))
        } else {
            self.waiting |= 1 << id.0;
            Ok(None)
        }
    }

    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        if self.active == 0 {
            return None;
        }
        self.active = 7 - (self.waiting | 1).leading_zeros() as u8;
        self.waiting &= !(1 << self.active);
        Some((self.parent, (self.active != 0).then_some(Id(self.active))))
    }

    fn busy(&self, id: Id) -> bool {
        (1..=3).contains(&id.0) && (self.active == id.0 || self.waiting & (1 << id.0) != 0)
    }
}

#[test]
fn rejection_preserves_order_and_parent() {
    let mut q = Urgent::default();
    assert_eq!(q.complete(), None);
    assert_eq!(q.post(Id(1), 16), Ok(Some(Id(1))));
    for i in [2, 3] {
        assert_eq!(q.post(Id(i), 32), Ok(None));
    }
    for i in [0, 1, 2, 3, 4, 255] {
        assert_eq!(q.post(Id(i), 64), Err(Id(i)));
    }
    for next in [Some(Id(3)), Some(Id(2)), None] {
        assert_eq!(q.complete(), Some((16, next)));
    }
    assert_eq!(q.post(Id(2), 48), Ok(Some(Id(2))));
    assert_eq!(q.complete(), Some((48, None)));
}
