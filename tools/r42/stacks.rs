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

#[test]
fn candidate_lifetime() {
    let mut c = tasks();
    c.create(64, 1, |_| Some(8)).unwrap();
    let old = c.candidate().unwrap();
    assert_eq!(c.activate_candidate(old), Some(8));
    assert_eq!(c.activate_candidate(old), None);
    c.save_current(16).unwrap();
    assert_eq!(c.activate_candidate(old), Some(16));
    c.save_current(16).unwrap();
    c.terminate().unwrap();
    assert_eq!(c.activate_candidate(old), None);
    c.create(64, 1, |_| Some(8)).unwrap();
    assert_eq!(c.activate_candidate(old), None);
    assert_eq!(c.activate(), Some(8));
}
#[test]
fn blocked_even_if_selected() {
    let mut s = Stacks::<2>::empty();
    let a = s.bind(0, 0, 64).unwrap();
    let b = s.bind(1, 64, 64).unwrap();
    assert!(s.suspend(a, true));
    assert!(!s.enter(a, 8));
    assert!(s.enter(b, 80));
    assert!(!s.enter(a, 8));
    assert!(s.detach(b, 88));
    assert!(!s.enter(a, 8));
    assert!(s.suspend(a, false) && s.enter(a, 8));
}
#[test]
fn traps() {
    use tt_foundation::port::Trap;
    for (a, x, event) in [
        (11, 255, Trap::Service),
        (15, 32, Trap::Clock),
        (22, 36, Trap::Receive),
    ] {
        assert_eq!(Trap::arm(a), Some(event));
        assert_eq!(Trap::ia32(x), Some(event));
    }
    for i in 0..=255 {
        assert_eq!(Trap::arm(i).is_some(), matches!(i, 11 | 15 | 22));
        assert_eq!(Trap::ia32(i).is_some(), matches!(i, 255 | 32 | 36));
    }
}
#[test]
fn noncurrent_or_foreign() {
    let mut c = tasks();
    let mut d = tasks();
    for ctl in [&mut c, &mut d] {
        ctl.create(64, 1, |_| Some(8)).unwrap();
    }
    assert!(c.activate_candidate(d.candidate().unwrap()).is_none());
    let a = c.candidate().unwrap();
    c.create(64, 3, |b| Some(b.offset() + 16)).unwrap();
    assert!(c.activate_candidate(a).is_none());
    assert_eq!(c.activate(), Some(80));
}

// A policy can acknowledge block and still keep suggesting the sleeper.
#[test]
fn policy_cannot_resume_a_sleeper() {
    use tinkertoy_rs::scheduler::{assembly::*, State};
    struct Sticky(Option<usize>);
    impl Schedule<2, 2, true> for Sticky {
        fn current(&self) -> Option<usize> {
            self.0
        }
        fn state(&self, id: usize) -> Option<State> {
            Some(if self.0 == Some(id) {
                State::Running
            } else {
                State::Vacant
            })
        }
        fn level(&self, _: usize) -> Option<usize> {
            Some(1)
        }
        fn remaining(&self, _: usize) -> Option<u16> {
            None
        }
    }
    impl Handle<Create> for Sticky {
        fn send(&mut self, c: Create) -> Outcome {
            self.0 = Some(c.0);
            Ok(self.0)
        }
    }
    impl Handle<Block> for Sticky {
        fn send(&mut self, _: Block) -> Outcome {
            Ok(self.0)
        }
    }
    impl Handle<Wake> for Sticky {
        fn send(&mut self, _: Wake) -> Outcome {
            Ok(self.0)
        }
    }
    let mut c: Controller<FreeList<2>, Constant<8>, 2, 2, true, Sticky, ()> =
        Controller::assemble(Allocator::new(FreeList::new(128)), Sticky(None));
    c.create(64, 1, |_| Some(8)).unwrap();
    assert_eq!(c.activate(), Some(8));
    c.save_current(24).unwrap();
    c.block().unwrap();
    assert_eq!(c.state(0), Some(State::Running));
    assert_eq!(c.activate(), None);
    c.wake_instance(c.candidate().unwrap()).unwrap();
    assert_eq!(c.activate(), Some(24));
}

#[test]
fn quantum_order_and_bounded_progress() {
    let mut c = tasks();
    for _ in 0..3 {
        c.create(64, 1, |b| Some(b.offset() + 8)).unwrap();
    }
    let mut counts = [0; 3];
    for tick in 0..60 {
        let task = c.candidate().unwrap().task();
        assert_eq!(task, (tick / 2) % 3);
        let sp = c.activate().unwrap();
        assert_eq!(sp, task * 64 + 8);
        counts[task] += 1;
        c.save_current(sp).unwrap();
        c.tick();
    }
    assert_eq!(counts, [20; 3]);
}

#[test]
fn trap_window_boundaries() {
    use tt_foundation::port::save_window;
    for (window, size, hardware) in [
        (save_window::<1024, 64, 32>(4096), 1024, 32),
        (save_window::<4096, 44, 32>(4096), 4096, 12),
    ] {
        let [lo, hi] = window.unwrap();
        assert_eq!((lo, hi), (4096 + 32, 4096 + size - hardware));
        for sp in (4088..=4096 + size + 8).step_by(4) {
            assert_eq!(
                (lo..=hi).contains(&sp),
                sp - 32 >= 4096 && sp + hardware <= 4096 + size
            );
        }
    }
}
#[test]
fn invalid_window() {
    use tt_foundation::port::save_window;
    assert_eq!(save_window::<64, 64, 32>(0), Some([32, 32]));
    assert_eq!(save_window::<63, 64, 32>(0), None);
    assert_eq!(save_window::<1024, 64, 65>(0), None);
    assert_eq!(save_window::<4096, 44, 32>(usize::MAX - 4095), None);
    assert_eq!(save_window::<1024, 64, 32>(usize::MAX - 8), None);
}
