#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::{Controller, Failure},
    memory::{Allocator, Constant, FreeList},
    runtime::{Id, Sensor},
};
use tt_foundation::stacks::{Chain, Stacks};

fn tasks() -> Controller<FreeList<3>, Constant<8>, 3, 4, true> {
    Controller::new(Allocator::new(FreeList::new(192)), 2)
}
#[test]
fn failed_init_and_preempted_exit() {
    let mut t = tasks();
    t.create(64, 1, |_| Some(16)).unwrap();
    assert_eq!(t.activate(), Some(16));
    assert_eq!(t.terminate(), Err(Failure::NotRunnable));
    assert!(t.save_current(64).is_err());
    t.save_current(24).unwrap();
    assert_eq!(t.create(64, 3, |_| None), Err(Failure::InvalidEntry));
    let child = t.create(64, 3, |b| Some(b.offset() + 8)).unwrap();
    assert_eq!(t.activate(), Some(72));
    t.save_current(80).unwrap();
    t.yield_now();
    let old = t.instance(child).unwrap();
    t.kill_instance(old).unwrap();
    assert_eq!(t.activate(), Some(24));
    t.save_current(24).unwrap();
    let new = t.create(64, 3, |b| Some(b.offset() + 16)).unwrap();
    assert_eq!(child, new);
    assert_eq!(t.kill_instance(old), Err(Failure::NotFound));
    t.block().unwrap();
    assert_eq!(t.wake_instance(old), Err(Failure::NotFound));
    t.wake_instance(t.instance(new).unwrap()).unwrap();
    assert_eq!(t.activate(), Some(80));
}
#[test]
fn delayed_reply_and_same_address() {
    let mut t = tasks();
    let mut data = [0u8; 192];
    t.create(64, 1, |_| Some(0)).unwrap();
    for _ in 0..6 {
        let c = t.create(64, 3, |b| Some(b.offset() + 8)).unwrap();
        let k = t.instance(c).unwrap();
        assert_eq!(t.activate(), Some(72));
        t.save_current(72).unwrap();
        t.block().unwrap();
        let w = t.hold_reply(c).unwrap();
        assert_eq!(t.wake_instance(k), Err(Failure::NotRunnable));
        assert_eq!(t.kill_instance(k), Err(Failure::NotRunnable));
        assert!(t.write_reply(&w, |sp| data[sp] = 37));
        assert_eq!(data[72], 37);
        t.kill_instance(k).unwrap();
        t.create(64, 3, |b| Some(b.offset() + 8)).unwrap();
        data[72] = 11;
        assert!(!t.write_reply(&w, |sp| data[sp] = 99));
        assert_eq!(data[72], 11);
        t.terminate().unwrap();
    }
}
#[test]
fn wrong_domain_and_lost_completion() {
    let mut a = Stacks::<2>::empty();
    let mut b = Stacks::<2>::empty();
    let x = a.bind(0, 0, 64).unwrap();
    let y = b.bind(0, 0, 64).unwrap();
    assert!(!b.retire(x) && !a.retire(y));
    let token = a.hold(x).unwrap();
    let other = b.hold(y).unwrap();
    assert!(!b.complete(&token, |_| panic!()));
    assert!(b.complete(&other, |_| {}));
    assert!(!a.retire(x) && !a.enter(x, 8));
    assert!(a.bind(1, 0, 64).is_none());
}
#[test]
fn serial_exhaustion_and_repeated_io() {
    let mut a = Stacks::<1, 3>::empty();
    let k = a.bind(0, 0, 64).unwrap();
    let t = a.hold(k).unwrap();
    assert!(a.complete(&t, |_| {}));
    let other = a.hold(k).unwrap();
    assert!(!a.complete(&t, |_| panic!()));
    assert!(!a.retire(k));
    assert!(a.complete(&other, |_| {}));
    assert!(a.hold(k).is_none() && a.retire(k));
    assert!(a.bind(0, 0, 64).is_none());
}
#[test]
fn ranges_and_wrong_execution() {
    let mut b = Stacks::<3>::empty();
    assert!(b.bind(2, usize::MAX - 7, 16).is_none());
    let a = b.bind(0, 64, 64).unwrap();
    assert!(b.bind(1, 60, 8).is_none());
    let c = b.bind(2, 0, 64).unwrap();
    assert!(b.enter(c, 32) && !b.enter(a, 72) && !b.detach(a, 72));
    assert!(!b.retire(c) && !b.detach(c, 64) && b.detach(c, 1));
    assert!(b.retire(c) && b.enter(a, 64));
}
#[test]
fn shared_chain_sibling() {
    let mut s = Sensor::new();
    assert_eq!(s.post(Id(1), 384), Ok(Some(Id(1))));
    assert_eq!(s.post(Id(3), 256), Ok(Some(Id(3))));
    assert_eq!(s.post(Id(2), 128), Ok(None));
    assert_eq!(s.complete(), Some((256, Some(Id(2)))));
    assert_eq!(s.complete(), Some((256, None)));
    assert_eq!(s.complete(), Some((384, None)));
    assert_eq!(s.complete(), None);
    let mut chain = Chain::<1>::empty();
    assert!(chain.push(5) && !chain.push(6));
    assert_eq!(chain.pop(), Some(5));
}
