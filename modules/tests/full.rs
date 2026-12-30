#![forbid(unsafe_code)]
use tt_modules::services::{full::*, pool::Error};

#[test]
fn cancel_partial_foreign_and_lost_loan() {
    let ch = Channel::<1, 2>::new();
    let other = Channel::<1, 2>::new();
    let mut f = Full::<1, 2, 2>::attach(&ch).unwrap();
    assert!(Full::<1, 2>::attach(&ch).is_none());
    let mut g = Full::<1, 2>::attach(&other).unwrap();
    let foreign = g.issue(0, 1).unwrap();
    let a = f.issue(0, 1).unwrap();
    assert!(!f.cancel(foreign, 1) && !f.cancel(a, 2));
    assert!(ch.lend(1, 0).is_none());
    let mut w = ch.lend(0, a.sequence()).unwrap();
    assert!(w.push(0x88));
    let mut w = w.finish().err().unwrap();
    assert!(f.cancel(a, 1) && !f.confirm_stopped(a));
    assert!(w.push(0x99)); // cancellation did not fence the writer
    assert_eq!(f.issue(0, 1), Err(Error::Busy));
    w.abort();
    assert_eq!(f.issue(0, 1), Err(Error::Busy));
    assert!(f.confirm_stopped(a));
    let b = f.issue(0, 1).unwrap();
    assert!(ch.lend(0, a.sequence()).is_none());
    assert!(ch.lend(0, b.sequence()).is_some()); // lost without returning
    assert!(f.cancel(b, 1) && !f.confirm_stopped(b));
    assert_eq!(f.issue(0, 1), Err(Error::Busy));
}

#[test]
fn concurrent_return_and_replay() {
    let ch = Channel::<1, 2>::new();
    let mut f = Full::<1, 2, 1>::attach(&ch).unwrap();
    let r = f.issue(0, 7).unwrap();
    std::thread::scope(|s| {
        let h = s.spawn(|| {
            let mut w = ch.lend(0, r.sequence()).unwrap();
            assert!(w.push(42) && w.push(255));
            w.finish().ok().unwrap().give()
        });
        let accepted = f.complete(r, r.sequence());
        h.join().unwrap();
        assert!(accepted || f.complete(r, r.sequence()));
    });
    assert!(!f.cancel(r, 7) && f.confirm_stopped(r) && f.notify(r));
    assert!(f.claim(r, 8).is_none());
    let d = f.claim(r, 7).unwrap();
    assert!(f.claim(r, 7).is_none());
    let other = Channel::<1, 2>::new();
    let mut g = Full::<1, 2>::attach(&other).unwrap();
    let d = g.commit(d, |_| panic!()).err().unwrap();
    assert!(f.commit(d, |v| v == &[42, 255]).ok() == Some(true));
    assert!(f.ack_pending(r) && !f.ack(r, 8) && f.ack_pending(r));
    assert!(f.claim(r, 7).is_none() && f.ack(r, 7) && !f.ack(r, 7));
    assert_eq!(f.issue(0, 7), Err(Error::Exhausted));
}

#[test]
fn endpoint_only_and_delayed_completion() {
    let mut e = Endpoint::new();
    assert!(e.begin(1).is_ok() && e.begin(2) == Err(2));
    assert!(e.resolve(&1) && e.begin(2).is_ok() && !e.resolve(&1) && e.resolve(&2));
    let ch = Channel::<1, 1>::new();
    let mut f = Full::<1, 1>::attach(&ch).unwrap();
    let a = f.issue(0, 1).unwrap();
    let mut w = ch.lend(0, a.sequence()).unwrap();
    assert!(w.push(255));
    let sealed = w.finish().ok().unwrap();
    assert!(f.cancel(a, 1) && !f.complete(a, a.sequence()));
    assert!(!f.confirm_stopped(a));
    sealed.give();
    assert!(f.confirm_stopped(a) && f.notice().is_none());
    let b = f.issue(0, 1).unwrap();
    assert!(!f.complete(a, a.sequence()) && !f.confirm_stopped(a));
    let mut w = ch.lend(0, b.sequence()).unwrap();
    assert!(w.push(7));
    let sealed = w.finish().ok().unwrap();
    assert!(!f.complete(b, a.sequence()) && f.complete(b, b.sequence()));
    assert!(!f.confirm_stopped(b));
    sealed.give();
    assert!(f.confirm_stopped(b) && f.notify(b));
    let d = f.claim(b, 1).unwrap();
    assert!(
        f.commit(d, |v| {
            assert_eq!(v, &[7]);
            false
        })
        .ok()
            == Some(false)
    );
    let d = f.claim(b, 1).unwrap();
    assert!(f.commit(d, |v| v == &[7]).ok() == Some(true));
    assert!(f.ack(b, 1));
}
