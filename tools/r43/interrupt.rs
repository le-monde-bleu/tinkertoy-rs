#![forbid(unsafe_code)]
use tinkertoy_rs::{
    port::{
        irq::{Channel, Gate, Packet},
        Trap,
    },
    runtime::Workers,
    task::{Dedicated, Task},
};
#[test]
fn exclusive_boot_and_nested_callback() {
    let g = Gate::new();
    assert!(g.enter().is_none());
    let init = g.initialize().unwrap();
    assert!(g.initialize().is_none() && g.enter().is_none());
    init.publish();
    for _ in 0..3 {
        let e = g.enter().unwrap();
        let p = Packet::<1>::poll(1, || {
            assert!(g.enter().is_none());
            Some(9)
        });
        e.finish();
        assert_eq!(p.bytes(), [9]);
        assert!(g.initialize().is_none());
    }
}
#[test]
fn lost_entry_keeps_gate_closed() {
    let g = Gate::new();
    g.initialize().unwrap().publish();
    core::mem::forget(g.enter().unwrap());
    assert!(g.enter().is_none() && g.initialize().is_none());
}
#[test]
fn vector_allowlist() {
    for v in 0..=255 {
        assert_eq!(Trap::arm(v).is_some(), matches!(v, 11 | 15 | 22));
        assert_eq!(Trap::ia32(v).is_some(), matches!(v, 255 | 32 | 36));
    }
}
#[test]
fn cancel_partial_before_completion() {
    let c = Channel::<2>::new();
    let r = c.start().unwrap();
    let n = r.notice();
    assert!(n.byte(3) && r.cancel());
    assert!(!r.cancel() && !n.byte(4));
    let r = r.retire().err().unwrap();
    assert!(c.start().is_none() && n.stopped() && !n.stopped());
    assert!(c.start().is_none());
    assert!(r.retire().ok().unwrap().is_none());
    let r = c.start().unwrap();
    let current = r.notice();
    assert!(!n.stopped() && !n.byte(7));
    assert!(current.byte(9) && current.byte(10));
    assert_eq!(r.retire().ok().unwrap().unwrap().bytes(), [9, 10]);
}
#[test]
fn completion_wins_then_duplicate() {
    let c = Channel::<1>::new();
    let r = c.start().unwrap();
    let n = r.notice();
    assert!(n.byte(2) && !n.byte(3) && !r.cancel() && !n.stopped());
    assert!(c.start().is_none());
    let snapshot = r.retire().ok().unwrap().unwrap();
    assert!(!n.byte(4));
    let r = c.start().unwrap();
    assert!(r.notice().byte(5));
    assert_eq!(snapshot.bytes(), [2]);
}
#[test]
fn forgotten_request_after_exit() {
    let c = Channel::<1>::new();
    let r = c.start().unwrap();
    let n = r.notice();
    core::mem::forget(r);
    assert!(n.byte(3) && !n.byte(4));
    assert!(c.start().is_none());
}
#[test]
fn separate_devices_and_zero_capacity() {
    assert!(Channel::<0>::new().start().is_none());
    let a = Channel::<1>::new();
    let b = Channel::<1>::new();
    let x = a.start().unwrap();
    let y = b.start().unwrap();
    assert!(x.notice().byte(1) && y.notice().byte(2));
    assert_eq!(y.retire().ok().unwrap().unwrap().bytes(), [2]);
    assert_eq!(x.retire().ok().unwrap().unwrap().bytes(), [1]);
}
#[test]
fn staged_partial_avoids_overread() {
    use core::mem::MaybeUninit;
    let mut buf = [MaybeUninit::<u8>::uninit(); 10];
    let mut w = Workers::new(core::array::from_fn(|_| Task {
        stack: Dedicated::default(),
        properties: (),
        io: Default::default(),
    }));
    w.save_current(4096);
    assert_eq!(w.block(buf.as_mut_ptr() as usize, 10), Some(1));
    let mut input = 0..11;
    for (available, done) in [(0, 0), (1, 1), (10, 9), (10, 10)] {
        let rx = w.receiver().unwrap();
        let mut src = input.by_ref().take(available);
        let p = Packet::<8>::poll(rx.remaining(), || src.next());
        let mut bytes = p.bytes().iter().copied();
        assert_eq!(
            rx.drain_into(&mut buf, || bytes.next()),
            Ok((done == 10).then_some(1))
        );
        assert_eq!(w.progress(1), Some(done));
    }
    assert_eq!(input.next(), Some(10));
    assert!(w.receiver().is_none());
}
#[test]
fn r36_old_queue_entry_after_restart() {
    use tinkertoy_rs::request::*;
    type P = Packet<tinkertoy_rs::identity::Ticket>;
    let mut d = RequestDomain::<Tagged, Ring<P>, Timer<P>>::default();
    let c = Channel::<1>::new();
    for v in [3, 7] {
        let r = c.start().unwrap();
        assert!(r.notice().byte(v));
        let p = r.retire().ok().unwrap().unwrap();
        assert!(d.start(p.bytes()[0]));
        assert_eq!(d.tick(), Poll::Queued);
        if v == 3 {
            assert!(d.restart().0);
        }
    }
    assert_eq!(d.deliver(), None);
    assert_eq!(d.deliver(), Some(7));
}
