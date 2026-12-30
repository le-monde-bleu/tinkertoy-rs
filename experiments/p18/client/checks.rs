use crate::{
    binding::{consumer, producer, queue, service::*, storage},
    Sink,
};
use tt_modules::services::full::{Notices, Phase::*, Request};

#[test]
fn encoding() {
    let p = storage::Store::default();
    let mut f = p.attach::<Request>().unwrap();
    for v in [0, 1, 127, 255] {
        let r = f.issue(0, 0).unwrap();
        let mut w = p.lend(0, r.sequence()).unwrap();
        producer::fill(&mut w, v);
        assert!(!w.push(3));
        w.finish().ok().unwrap().give();
        assert!(f.complete(r, r.sequence()) && f.confirm_stopped(r) && f.notify(r));
        let d = f.claim(r, 0).unwrap();
        assert_eq!(f.commit(d, |b| b == &[v]).ok(), Some(true));
        assert!(f.ack(r, 0));
    }
}
#[test]
fn banks() {
    let p = storage::Store::default();
    let mut f = p.attach::<Request>().unwrap();
    assert!(p.attach::<Request>().is_none());
    let a = f.issue(0, 0).unwrap();
    let b = f.issue(1, 1).unwrap();
    let mut w = p.lend(1, b.sequence()).unwrap();
    assert!(w.push(9));
    w.finish().ok().unwrap().give();
    assert!(!f.complete(a, a.sequence()));
    assert!(f.complete(b, b.sequence()));
    assert!(p.lend(0, a.sequence()).is_some());
}
#[test]
fn mailbox() {
    let p = tt_modules::services::full::Channel::<2, 1>::new();
    let mut f = p.owner().unwrap();
    for i in 0..2 {
        let k = f.issue(i, i as u8).unwrap();
        let q = queue::Queue::offer(k).unwrap();
        assert_eq!(q.front(), k);
    }
}
#[test]
fn sink() {
    let mut s = Sink::default();
    assert!(!consumer::consume(&mut s, &[55], false));
    assert_eq!(s.commits, 0);
    assert!(consumer::consume(&mut s, &[77], true));
    assert_eq!((s.commits, s.last), (1, 77));
}
macro_rules! setup {
    ($f:ident) => {
        let pool = Store::default();
        let mut $f = Service::new(&pool);
    };
}
macro_rules! pending {
    ($f:ident,$i:expr) => {{
        let k = $f.issue($i, 44).unwrap();
        $f.seal($i);
        assert!($f.complete(k));
        assert!(!$f.stopped(k));
        $f.release($i);
        assert!($f.stopped(k));
        k
    }};
}
#[test]
fn cancellation() {
    setup!(f);
    let a = f.issue(0, 10).unwrap();
    assert!(f.cancel(a));
    assert!(!f.stopped(a) && f.issue(0, 20).is_none());
    f.release(0);
    assert!(f.stopped(a) && !f.stopped(a));
    let b = f.issue(0, 20).unwrap();
    f.seal(0);
    assert!(!f.complete(a) && !f.cancel(a) && !f.stopped(a) && f.complete(b));
}
#[test]
fn domains() {
    setup!(f);
    setup!(g);
    let a = f.issue(0, 5).unwrap();
    let b = g.issue(0, 5).unwrap();
    f.seal(0);
    assert!(!f.complete(b) && !f.cancel(b) && f.complete(a));
}
#[test]
fn publication() {
    setup!(f);
    let a = f.issue(1, 2).unwrap();
    assert!(!f.complete(a));
    f.seal(1);
    assert!(!f.stopped(a));
    f.release(1);
    assert!(f.complete(a) && !f.complete(a) && f.stopped(a));
}
#[test]
fn pressure() {
    setup!(f);
    let a = pending!(f, 0);
    let b = pending!(f, 1);
    assert!(f.notify(a) && !f.notify(b) && !f.claim(a, 1) && f.claim(a, 0));
    let mut s = Sink::default();
    assert!(!f.notify(b) && !f.claim(a, 0));
    assert_eq!(f.consume(&mut s, false), Some(false));
    assert!(!f.notify(b) && f.claim(a, 0));
    assert_eq!(f.consume(&mut s, true), Some(true));
    assert!(f.notify(b));
}
#[test]
fn exactly_once() {
    setup!(f);
    let a = pending!(f, 0);
    let mut s = Sink::default();
    assert!(f.notify(a) && f.claim(a, 0));
    assert_eq!(f.consume(&mut s, true), Some(true));
    assert_eq!(f.consume(&mut s, true), None);
    assert!(f.issue(0, 0).is_none() && !f.claim(a, 0) && f.ack(a) && !f.ack(a));
    assert_eq!((s.commits, s.last), (1, 44));
}
#[test]
fn trace() {
    #[derive(Clone, Copy)]
    enum Event {
        Issue,
        Cancel,
        Complete,
        Stop,
        Full,
        Notify,
        Claim,
        Fail,
        Commit,
        Ack,
    }
    use Event::*;
    setup!(f);
    let mut keys = [None; 3];
    let mut s = Sink::default();
    for ((op, i, expected), (state, count)) in
        include!("events.rs").into_iter().zip(include!("states.rs"))
    {
        let k = keys[i];
        let ok = match op {
            Issue => f.issue(0, 10 * i as u8).is_some_and(|r| {
                keys[i] = Some(r);
                true
            }),
            Cancel => f.cancel(k.unwrap()),
            Complete => {
                if i == 2 {
                    f.seal(0)
                }
                f.complete(k.unwrap())
            }
            Stop => {
                f.release(0);
                f.stopped(k.unwrap())
            }
            Full => {
                let b = f.issue(1, 99).unwrap();
                f.seal(1);
                assert!(f.complete(b));
                f.release(1);
                assert!(f.stopped(b));
                assert!(f.notify(b));
                let accepted = f.notify(k.unwrap());
                let mut tmp = Sink::default();
                assert!(f.claim(b, 1) && f.consume(&mut tmp, true) == Some(true) && f.ack(b));
                assert_eq!(tmp.last, 99);
                accepted
            }
            Notify => f.notify(k.unwrap()),
            Claim => f.claim(k.unwrap(), 0),
            Fail | Commit => {
                let ready = matches!(op, Commit);
                f.consume(&mut s, ready) == Some(ready)
            }
            Ack => f.ack(k.unwrap()),
        };
        assert_eq!((ok, f.phase(0), s.commits), (expected, state, count));
    }
    assert_eq!((s.last, s.commits), (20, 1));
}
