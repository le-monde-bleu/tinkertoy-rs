#[path = "../tools/route_a/model.rs"]
mod model;
use model::Sampler;
use tinkertoy_rs::{
    identity::Ticket,
    request::{Ring, Shift},
    transfer::*,
};

#[test]
fn oracle_smoke() {
    model::run(3);
}

#[test]
fn obsolete_write_cannot_reach_recycled_task() {
    let mut bytes = [0; 1];
    let mut a = Sampler::<OneShot, Ring<()>>::new(&mut bytes);
    a.start().unwrap();
    a.restart();
    assert!(a.write(77));
    assert!(!a.reset() && a.stop() && !a.write(88));
    assert!(!a.reset() && a.release());
    for _ in 0..1024 {
        assert_eq!(a.start(), Err(Refusal::Busy));
        assert!(!a.dispatch(|_, _| panic!()));
    }
    assert_eq!(a.state(), (1, Phase::Retiring, None));
    assert_eq!(a.signal(), Notice::Queued);
    assert_eq!(a.signal(), Notice::Closed);
    assert!(!a.dispatch(|_, _| panic!()));
    assert_eq!(a.state(), (1, Phase::Free, None));
    a.start().unwrap();
    assert!(a.stop() && a.release());
    assert_eq!(a.signal(), Notice::Queued);
    assert!(a.dispatch(|_, v| assert_eq!(v, 0)));
}

#[test]
fn tagged_late_replay_and_wrong_owner() {
    let (mut x, mut y) = ([0], [0]);
    let mut a = Channel::<Tagged>::new(&mut x).unwrap();
    let mut b = Channel::<Tagged>::new(&mut y).unwrap();
    let w = a.submit().unwrap();
    let z = b.submit().unwrap();
    assert_eq!(a.advance_device(), Notice::Queued);
    let stale = a.notification().unwrap();
    let wrong = b.give_back(w.stop()).unwrap_err();
    assert!(!b.returned() && !a.returned());
    assert!(a.cancel());
    a.give_back(wrong).unwrap();
    let mut next = a.submit().unwrap();
    next.bytes()[0] = 9;
    a.give_back(next.stop()).unwrap();
    b.give_back(z.stop()).unwrap();
    assert!(b.replay(stale) && a.replay(stale));
    assert_eq!(a.advance_device(), Notice::Backpressure);
    assert_eq!((a.poll(), b.poll()), (None, None));
    assert_eq!(a.advance_device(), Notice::Queued);
    assert_eq!(a.poll(), None);
    assert_eq!(a.poll(), Some([9]));
    assert!(a.replay(stale));
    assert_eq!(a.poll(), None);
    assert_eq!(b.phase(), Phase::Waiting);
}

#[test]
fn explicit_drain_requires_return_and_flushes_both_records() {
    let mut b = [0];
    let mut a = Sampler::<Draining, Shift<()>>::new(&mut b);
    a.start().unwrap();
    assert!(a.cancel() && !a.drain());
    assert_eq!(a.signal(), Notice::Queued);
    assert_eq!(a.signal(), Notice::Queued);
    assert_eq!(a.signal(), Notice::Backpressure);
    assert!(a.stop() && !a.drain() && a.release());
    assert_eq!(a.start(), Err(Refusal::Busy));
    assert!(a.drain());
    a.start().unwrap();
    assert!(a.write(55) && a.stop() && a.release());
    assert!(!a.dispatch(|_, _| panic!()));
    assert_eq!(a.signal(), Notice::Queued);
    assert!(a.dispatch(|_, v| assert_eq!(v, 55)));
}

#[test]
fn reentrant_callback_commits_before_restart_and_exhaustion() {
    let mut b = [0];
    let mut a = Sampler::<Tagged, Ring<Ticket>, 2>::new(&mut b);
    a.start().unwrap();
    assert!(a.write(10) && a.stop());
    assert_eq!(a.signal(), Notice::Queued);
    assert!(!a.dispatch(|_, _| panic!()));
    assert!(a.release());
    assert!(a.dispatch(|app, v| {
        assert_eq!((v, app.state()), (10, (1, Phase::Free, Some(10))));
        assert!(!app.cancel());
        app.restart();
        app.start().unwrap();
        assert!(app.write(20));
    }));
    assert_eq!(a.state(), (0, Phase::Waiting, None));
    assert!(a.stop() && a.release() && a.cancel() && a.reset());
    assert_eq!(a.start(), Err(Refusal::Exhausted));
    assert_eq!(a.state(), (1, Phase::Free, None));
}

#[test]
fn missing_end_requires_explicit_reset() {
    let mut b = [0; 4];
    let mut a = Channel::<OneShot, 4>::new(&mut b).unwrap();
    let w = a.submit().unwrap();
    assert!(a.cancel() && !a.reset());
    let stopped = w.stop();
    assert!(!a.reset());
    a.give_back(stopped).unwrap();
    assert!(a.reset());
    let mut next = a.submit().unwrap();
    next.bytes().copy_from_slice(&[7, 6, 5, 4]);
    a.give_back(next.stop()).unwrap();
    assert_eq!(a.poll(), None);
    assert_eq!(a.advance_device(), Notice::Queued);
    assert_eq!(a.poll(), Some([7, 6, 5, 4]));
}
