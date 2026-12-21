use tinkertoy_rs::{
    events::{RegisterError, Registry},
    identity::{Domain, Fixed, PostError, Ticket},
    kernel::{Policy, Preempt},
    request::*,
    runtime::{Events, Id, Valve, Workers},
    task::{Dedicated, Task},
};

struct Low;
impl Policy<Id> for Low {
    fn before(a: &Id, b: &Id) -> bool {
        a.0 < b.0
    }
}
#[test]
fn policy_and_table_are_independent() {
    let mut a = Domain::<Events<Low, Preempt>, _>::bind(Fixed(|| [1, 10, 20, 30]));
    assert_eq!(a.post(Id(3), 800), Ok(Some(30)));
    assert_eq!(a.post(Id(1), 704), Ok(Some(10)));
    assert_eq!(a.complete(), Some((704, None)));
    assert!(a.busy(Id(3)));
    let mut d = Domain::<Valve, _>::bind(Registry::new([1, 10, 20, 30]));
    assert_eq!(d.unregister(Id(0)), Err(RegisterError::Invalid));
    d.unregister(Id(2)).unwrap();
    assert_eq!(d.try_post(Id(2), 123), Err(PostError::Missing));
    d.post(Id(1), 777).unwrap();
    for _ in 0..4 {
        assert_eq!(d.try_post(Id(3), 666), Ok(None));
    }
    assert_eq!(d.try_post(Id(3), 555), Err(PostError::Full));
    assert_eq!(d.unregister(Id(3)), Err(RegisterError::Busy));
    d.register(Id(3), 33).unwrap();
    for _ in 0..4 {
        assert_eq!(d.complete(), Some((777, Some(33))));
    }
    assert_eq!(d.complete(), Some((777, None)));
    d.unregister(Id(3)).unwrap();
}
#[test]
fn suspended_task_does_not_follow_current_sp() {
    let mut w = Workers::new(core::array::from_fn(|_| Task {
        stack: Dedicated::default(),
        properties: (),
        io: Default::default(),
    }));
    w.save_current(4096);
    assert_eq!(w.block(usize::MAX, 1), None);
    assert_eq!(w.block(4200, 2), Some(1));
    w.save_current(8192);
    assert_eq!(w.receiver().unwrap().destination(), (1, 4096, 4200, 2));
    assert_eq!(w.byte(3, |a, b| assert_eq!((a, b), (4200, 3))), None);
    assert_eq!(w.completion(1), None);
    assert_eq!(w.byte(4, |a, b| assert_eq!((a, b), (4201, 4))), Some(1));
    assert_eq!(w.completion(1), Some((4096, 2)));
    assert_eq!(w.current_sp(), 8192);
    assert_eq!(w.completion(4), None);
}
type P = Packet<Ticket>;
type Requests = RequestDomain<Tagged, Ring<P>, Timer<P>>;
#[test]
fn same_type_distinct_destinations() {
    let (mut a, mut b) = (Requests::default(), Requests::default());
    assert!(a.start(11) && b.start(22));
    assert_eq!(a.tick(), Poll::Queued);
    assert_eq!(a.forward_to(&mut b), None);
    assert_eq!(b.tick(), Poll::Queued);
    assert_eq!(b.deliver(), Some(22));
    assert_eq!(b.deliver(), None);
    assert_eq!(b.sample(), Some(22));
    assert_eq!(b.cancel(), (false, 0));
    assert_eq!(b.sample(), Some(22));
    assert_eq!(b.restart(), (false, 0));
    assert_eq!(b.sample(), None);
    assert_eq!(a.cancel(), (true, 0));
}
#[test]
fn overflow_aborts_only_live_wait() {
    let mut d = Requests::default();
    for i in 0..2 {
        assert!(d.start(i));
        assert_eq!(d.tick(), Poll::Queued);
        assert_eq!(d.cancel(), (true, 0));
    }
    assert!(d.start(44));
    assert_eq!(d.tick(), Poll::Overflow(true));
    assert_eq!(d.cancel(), (false, 0));
    assert_eq!((d.deliver(), d.deliver()), (None, None));
    assert!(d.start(55));
    assert_eq!(d.tick(), Poll::Queued);
    assert_eq!(d.deliver(), Some(55));
}
#[test]
fn late_device_after_cancel() {
    let mut d = RequestDomain::<Tagged, Shift<P>, Device<P>>::default();
    assert!(d.start(11));
    assert_eq!(d.cancel(), (true, 0));
    assert!(!d.start(12));
    assert_eq!(d.tick(), Poll::Idle);
    assert_eq!(d.tick(), Poll::Idle);
    assert_eq!(d.tick(), Poll::Queued);
    assert!(d.start(12));
    assert_eq!(d.deliver(), None);
    for _ in 0..3 {
        d.tick();
    }
    assert_eq!(d.deliver(), Some(12));
}
