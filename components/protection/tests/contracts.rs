#![forbid(unsafe_code)]
use std::cell::Cell;
use tinkertoy_rs::{
    memory::{Block, Book},
    scheduler::{Fits, Ready},
    transfer::{Channel, Notice, Tagged, Transport},
};
use tt_protection::*;

fn complete<const H: bool, Q: Transport<Ticket>>(f: &mut Delivery<'_, H, Q>, r: Request, v: u8) {
    assert!(f.write(r, v));
    assert!(f.notice(r));
    assert!(f.stop(r));
    assert!(f.give(r));
}

#[test]
fn issue_owner() {
    let mut a = [[0]; 2];
    let mut b = [[0]; 2];
    let mut x = Delivery::<true>::new(&mut a).unwrap();
    let mut y = Delivery::<true>::new(&mut b).unwrap();
    assert!(x.issue(2).is_none());
    let k = x.issue(0).unwrap();
    let j = y.issue(0).unwrap();
    assert_eq!(k.serial(), 1);
    assert_ne!(k, j);
    assert!(!x.write(j, 42) && !x.notice(j) && !x.cancel(j) && !x.stop(j) && !x.give(j));
    assert!(x.issue(0).is_none());
    complete(&mut x, k, 42);
    complete(&mut y, j, 42);
    assert!(x.commit(j, |_| panic!()).is_none());
    let p = x.commit(k, Some).unwrap();
    let q = y.commit(j, Some).unwrap();
    assert!(!x.ack(q) && !y.ack(p));
    assert_eq!(x.pending(), Some(p));
    assert!(x.ack(p) && y.ack(q));
}

#[test]
fn producer_order() {
    let mut buf = [[0]; 2];
    let mut f = Delivery::<false>::new(&mut buf).unwrap();
    let r = f.issue(0).unwrap();
    assert!(!f.notice(r) && !f.stop(r) && !f.give(r));
    assert!(!f.write(r, 126) && f.write(r, 125) && !f.write(r, 20));
    assert!(f.stop(r) && !f.stop(r) && !f.write(r, 0));
    assert!(f.give(r) && !f.give(r));
    assert!(f.commit(r, Some).is_none());
    assert!(f.notice(r) && !f.notice(r));
    assert_eq!(f.commit(r, Some).unwrap().byte, 125);
    assert!(f.commit(r, Some).is_none());
}

#[test]
fn timeout_late() {
    let mut buf = [[0]; 2];
    let mut f = Delivery::<true>::new(&mut buf).unwrap();
    let r = f.issue(0).unwrap();
    assert!(f.cancel(r) && !f.cancel(r));
    assert!(f.issue(0).is_none() && !f.give(r));
    // Withdrawal cannot revoke a device's outstanding write.
    assert!(f.write(r, 77) && f.notice(r) && f.stop(r));
    assert!(f.issue(0).is_none() && f.give(r));
    let s = f.issue(0).unwrap();
    assert_eq!(s.serial(), 2);
    assert!(!f.notice(r) && !f.write(r, 3) && !f.stop(r) && !f.give(r) && !f.cancel(r));
    complete(&mut f, s, 19);
    assert!(f.commit(r, Some).is_none());
    assert_eq!(f.commit(s, Some).unwrap().byte, 19);
}

#[test]
fn ack_backpressure() {
    let mut buf = [[0]; 2];
    let mut f = Delivery::<true, Shift<Ticket>>::new(&mut buf).unwrap();
    let a = f.issue(0).unwrap();
    let b = f.issue(1).unwrap();
    complete(&mut f, a, 29);
    complete(&mut f, b, 31);
    assert!(f.commit(a, |_| None).is_none());
    assert_eq!(f.pending(), None);
    assert!(f.issue(0).is_none());
    let rec = f.commit(a, |v| Some(v + 1)).unwrap();
    assert!(f.commit(b, |_| panic!()).is_none());
    for bad in [
        ResultRecord { request: b, ..rec },
        ResultRecord { byte: 0, ..rec },
        ResultRecord { goal: 0, ..rec },
    ] {
        assert!(!f.ack(bad));
        assert_eq!(f.pending(), Some(rec));
    }
    assert!(f.ack(rec) && !f.ack(rec));
    let retry = f.commit(b, Some).unwrap();
    assert_eq!(retry.byte, 31);
    assert!(!f.ack(rec));
    assert!(f.ack(retry) && f.commit(b, Some).is_none());
}

#[test]
fn fifo_loan() {
    let mut a = [0];
    let mut b = [0];
    let mut x = Channel::<Tagged>::new(&mut a).unwrap();
    let mut y = Channel::<Tagged>::new(&mut b).unwrap();
    let mut first = x.submit().unwrap();
    first.bytes()[0] = 7;
    let held = y.submit().unwrap();
    assert_eq!(x.advance_device(), Notice::Queued);
    let stale = x.notification().unwrap();
    let same = y.give_back(first.stop()).unwrap_err();
    assert!(x.give_back(same).is_ok());
    assert_eq!(x.poll(), Some([7]));
    let mut next = x.submit().unwrap();
    next.bytes()[0] = 9;
    assert!(x.replay(stale) && x.replay(stale) && !x.replay(stale));
    assert_eq!(x.advance_device(), Notice::Backpressure);
    assert!(x.give_back(next.stop()).is_ok());
    assert_eq!(x.poll(), None);
    assert_eq!(x.advance_device(), Notice::Queued);
    assert_eq!(x.poll(), None);
    assert_eq!(x.poll(), Some([9]));
    assert_eq!(x.poll(), None);
    assert!(y.cancel() && y.give_back(held.stop()).is_ok());
}

fn domain() -> Domain<FreeList<2>> {
    Domain::new(FreeList::new(256), 256, Linked::default()).unwrap()
}

#[test]
fn registration_rollback() {
    let mut d = domain();
    assert!(d.register(4, || panic!()).is_err());
    assert!(d.register(1, || false).is_err());
    assert!(d.current().is_none());
    let a = d.register(1, || true).unwrap();
    assert!(!d.park(a, 64) && !d.retire(a));
    assert!(d.register(3, || false).is_err());
    assert_eq!(d.current(), Some(a));
    let b = d.register(3, || true).unwrap();
    assert_eq!(d.current(), Some(b));
    assert!(d.register(1, || panic!()).is_err());
    assert_eq!(d.current(), Some(b));
}

#[test]
fn frame_last_use() {
    let mut d = domain();
    let mut foreign = domain();
    let a = d.register(1, || true).unwrap();
    let b = d.register(3, || true).unwrap();
    let _ = foreign.register(1, || true).unwrap();
    let x = foreign.register(3, || true).unwrap();
    assert!(!d.park(x, 64) && !d.park(a, 64) && !d.retire(b));
    for offset in [1, 65, 72, usize::MAX] {
        assert!(!d.park(b, offset));
        assert_eq!(d.current(), Some(b));
    }
    assert!(d.park(b, 64));
    assert_eq!(d.current(), Some(a));
    assert!(d.saved(x).is_none() && !d.discard(x) && !d.wake(x));
    assert!(!d.retire(b) && d.saved(b) == Some(&64));
    assert!(d.wake(b) && !d.wake(b) && d.saved(b).is_none());
    assert!(d.park(b, 0) && d.discard(b) && !d.discard(b) && !d.wake(b));
    assert!(d.retire(b) && !d.retire(b));
    let c = d.register(3, || true).unwrap();
    assert_eq!(c.slot(), b.slot());
    assert_ne!(c, b);
    assert!(!d.park(b, 64) && !d.retire(b) && d.current() == Some(c));
}

struct Diverge<'a>(&'a Cell<usize>);
impl Fits<2, 4> for Diverge<'_> {}
impl Ready for Diverge<'_> {
    fn top(&self) -> Option<(usize, usize)> {
        (self.0.get() > 0).then_some((3, 99))
    }
    fn push(&mut self, _: usize, _: usize, _: fn(usize, usize, usize) -> bool) {
        self.0.set(self.0.get() + 1)
    }
    fn remove(&mut self, _: usize, _: usize) {
        panic!("provider must be quarantined")
    }
}
#[test]
fn ready_isolation() {
    let calls = Cell::new(0);
    let mut d = Domain::new(Fast::<128>::new(2), 256, Diverge(&calls)).unwrap();
    let a = d.register(1, || true).unwrap();
    let b = d.register(1, || true).unwrap();
    assert_eq!(d.current(), Some(a));
    d.rotate();
    assert_eq!(d.current(), Some(b));
    assert!(d.park(b, 8) && d.current() == Some(a));
    assert!(d.wake(b) && !d.wake(b));
    assert_eq!(calls.get(), 1);
}

struct Fault<'a> {
    calls: &'a Cell<usize>,
    refuse: bool,
}
impl Book for Fault<'_> {
    fn take(&mut self, n: usize) -> Option<Block> {
        self.calls.set(self.calls.get() + 1);
        FreeList::<1>::new(128).take(n)
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        if self.refuse {
            Err(b)
        } else {
            Ok(())
        }
    }
}
#[test]
fn book_quarantine() {
    for refuse in [false, true] {
        let calls = Cell::new(0);
        let mut d = Domain::new(
            Fault {
                calls: &calls,
                refuse,
            },
            256,
            Linked::<2, 4>::default(),
        )
        .unwrap();
        let first = d.register(1, || !refuse).ok();
        assert!(d.register(1, || panic!()).is_err());
        assert!(d.register(1, || panic!()).is_err());
        assert_eq!(calls.get(), if refuse { 1 } else { 2 });
        assert_eq!(d.current(), first);
    }
}

struct RefusePut(FreeList<2>);
impl Book for RefusePut {
    fn take(&mut self, n: usize) -> Option<Block> {
        self.0.take(n)
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        Err(b)
    }
}
#[test]
fn failed_reclaim_closes_admission() {
    let mut d = Domain::new(
        RefusePut(FreeList::new(256)),
        256,
        Linked::<2, 4>::default(),
    )
    .unwrap();
    let a = d.register(1, || true).unwrap();
    let b = d.register(3, || true).unwrap();
    assert!(d.park(b, 64) && d.discard(b) && d.retire(b));
    assert!(!d.retire(b) && d.current() == Some(a));
    assert!(d.register(3, || panic!()).is_err());
    assert_eq!(d.current(), Some(a));
}
