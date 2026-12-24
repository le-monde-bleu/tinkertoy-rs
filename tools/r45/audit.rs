#![forbid(unsafe_code)]
#![cfg(test)]
use std::{
    mem::forget,
    panic::{catch_unwind, AssertUnwindSafe},
};
use tt_foundation::{
    grant::*,
    port::{irq::*, Stack},
    stacks::*,
};

struct Head;
impl Placement for Head {
    fn suggest(_: View<'_>, length: usize) -> Option<Candidate> {
        Some(Candidate { start: 0, length })
    }
}
struct Fail;
impl Placement for Fail {
    fn suggest(_: View<'_>, _: usize) -> Option<Candidate> {
        panic!("no proposal")
    }
}
#[repr(align(8))]
struct Bytes([u8; 16]);

#[test]
fn nested_and_abandoned() {
    let mut x = Bytes([1; 16]);
    let mut y = Bytes([2; 16]);
    with_pool::<2, _>(&mut x.0, |mut a| {
        assert!(catch_unwind(AssertUnwindSafe(|| {
            a.allocate::<Fail>(1, 1);
        }))
        .is_err());
        let g = a.allocate::<Head>(7, 8).unwrap();
        with_pool::<2, _>(&mut y.0, |mut b| {
            let h = b.allocate::<Head>(1, 1).unwrap();
            b.bytes(&h).copy_from_slice(a.bytes(&g));
            b.release(h);
        })
        .unwrap();
        forget(g);
        assert!(a.allocate::<Head>(8, 1).is_none());
    })
    .unwrap();
    assert_eq!(&y.0[..8], &[1; 8]);
    assert!(with_pool::<1, _>(&mut x.0[1..9], |_| ()).is_none());
}

#[test]
fn interrupted_store() {
    let mut s = Stacks::<2, 3>::empty();
    let k = s.bind(0, 0, 8).unwrap();
    let w = s.hold(k).unwrap();
    let mut other = Stacks::<2, 3>::empty();
    let q = other.bind(0, 0, 8).unwrap();
    assert!(!other.valid(k) && !s.valid(q));
    assert!(catch_unwind(AssertUnwindSafe(|| {
        s.complete(&w, |_| panic!("stop"));
    }))
    .is_err());
    assert!(!s.retire(k) && !s.enter(k, 0));
    assert!(s.complete(&w, |i| assert_eq!(i, 0)));
    let lost = s.hold(k).unwrap();
    forget(lost);
    assert!(!s.complete(&w, |_| unreachable!()) && !s.retire(k));
    assert!(s.bind(1, 8, 8).is_none());
}
#[test]
fn gate_loss() {
    let gate = Gate::new();
    assert!(gate.enter().is_none());
    forget(gate.initialize().unwrap());
    assert!(gate.enter().is_none() && gate.initialize().is_none());
    let gate = Gate::new();
    gate.initialize().unwrap().publish();
    let e = gate.enter().unwrap();
    assert!(gate.enter().is_none());
    e.finish();
    let _ = catch_unwind(AssertUnwindSafe(|| {
        let _e = gate.enter().unwrap();
        panic!("halt")
    }));
    assert!(gate.enter().is_none() && gate.initialize().is_none());
}
#[test]
fn late_completion() {
    let ch = Channel::<2>::new();
    let req = ch.start().unwrap();
    let old = req.notice();
    assert!(old.byte(1) && req.cancel() && !old.byte(2) && old.stopped());
    assert!(matches!(req.retire(), Ok(None)));
    let req = ch.start().unwrap();
    let now = req.notice();
    assert!(!old.byte(3) && now.byte(4) && !old.stopped());
    let req = req.retire().err().unwrap();
    assert!(now.byte(5));
    assert_eq!(req.retire().ok().flatten().unwrap().bytes(), &[4, 5]);
    forget(ch.start().unwrap());
    assert!(ch.start().is_none());
}
#[test]
fn edges() {
    for base in [0, 8, usize::MAX - 64, usize::MAX - 63] {
        let f = Stack::<64, 16, 8>::new(base);
        for off in [0, 1, 48, 56, 64, usize::MAX] {
            let sp = base.wrapping_add(off);
            assert_eq!(
                f.frame(sp),
                base.checked_add(64).is_some() && off <= 48 && sp % 8 == 0
            );
            assert!(!f.payload(sp, usize::MAX, 1));
        }
    }
    let mut chain = Chain::<2>::empty();
    assert!(chain.push(7) && chain.push(9) && !chain.push(1));
    assert_eq!(
        [chain.pop(), chain.pop(), chain.pop()],
        [Some(9), Some(7), None]
    );
}

#[cfg(not(miri))]
mod model;
