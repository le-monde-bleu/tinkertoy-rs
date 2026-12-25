#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::{modules::Scheduler, Id};
/// Intentional FIFO alternative. The telemetry request precedes the alarm.
#[derive(Default)]
pub struct Fifo {
    active: u8,
    waiting: [u8; 2],
    parent: usize,
}
pub type Urgent = Fifo;
impl Scheduler<4> for Fifo {
    fn busy(&self, id: Id) -> bool {
        (1..=3).contains(&id.0) && (self.active == id.0 || self.waiting.contains(&id.0))
    }
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        if !(1..=3).contains(&id.0) || self.busy(id) {
            return Err(id);
        }
        if self.active == 0 {
            self.parent = sp;
            self.active = id.0;
            return Ok(Some(id));
        }
        let slot = self.waiting.iter_mut().find(|x| **x == 0).ok_or(id)?;
        *slot = id.0;
        Ok(None)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        if self.active == 0 {
            return None;
        }
        self.active = self.waiting[0];
        self.waiting = [self.waiting[1], 0];
        Some((self.parent, (self.active != 0).then_some(Id(self.active))))
    }
}
#[test]
fn parent() {
    let mut s = Fifo::default();
    assert_eq!(s.post(Id(1), 16), Ok(Some(Id(1))));
    for i in [2, 3] {
        assert_eq!(s.post(Id(i), 24), Ok(None));
    }
    for i in [0, 1, 2, 3, 4] {
        assert_eq!(s.post(Id(i), 36), Err(Id(i)));
    }
    for next in [Some(Id(2)), Some(Id(3)), None] {
        assert_eq!(s.complete(), Some((16, next)));
    }
    assert_eq!(s.complete(), None);
}
