#![forbid(unsafe_code)]
use native_requests::{assembly::assemble, Reading, SingleFlight};
use tinkertoy_rs::{
    identity::Ticket,
    interaction::{Delivery, Endpoint, Error, Message, ResultKind},
    interfaces::Pool,
    request::{Poll, Queue, Ring, Shift},
    transfer::{Channel, Draining, Notice, OneShot, Tagged},
};

fn domain<Q: Queue<Reading>>() {
    let mut x = assemble::<SingleFlight<Q>>();
    let mut y = assemble::<SingleFlight<Q>>();
    assert!(x.start(41) && y.start(55));
    assert_eq!(x.cancel(), (true, 0));
    assert!(!x.start(42));
    for step in [Poll::Idle, Poll::Idle, Poll::Queued] {
        assert_eq!(x.tick(), step)
    }
    assert!(x.start(42));
    assert_eq!(x.forward_to(&mut y), None);
    for _ in 0..3 {
        x.tick();
        y.tick();
    }
    assert_eq!(y.deliver(), Some(55));
    x.restart();
    assert!(x.start(43));
    assert_eq!(x.deliver(), None);
    assert_eq!(x.sample(), None);
    for _ in 0..3 {
        x.tick();
    }
    assert_eq!(x.deliver(), Some(43));
    assert_eq!(x.sample(), Some(43));
}
#[test]
fn domain_ring() {
    domain::<Ring<Reading>>()
}
#[test]
fn domain_shift() {
    domain::<Shift<Reading>>()
}
#[test]
fn peer_evidence() {
    let mut drain = Endpoint::<Draining, Ring<Message>, false, 1>::default();
    let id = drain.begin(0, 1).unwrap();
    drain.tick();
    assert_eq!(drain.receive().unwrap().result, ResultKind::Timeout);
    assert!(!drain.barrier(id + 1) && !drain.response(0, 99));
    assert_eq!(drain.begin(0, 1), Err(Error::Busy));
    assert!(drain.barrier(id));
    assert!(drain.begin(0, 1).is_ok());
    let mut single = Endpoint::<OneShot, Shift<Message>, false, 1>::default();
    let id = single.begin(0, 3).unwrap();
    assert!(single.cancel(0, id));
    assert_eq!(single.begin(0, 3), Err(Error::Busy));
    assert!(!single.barrier(id));
    assert!(!single.response(0, 99));
    assert!(single.begin(0, 3).is_ok());
}
#[test]
fn saturated_slots_recover_in_completion_order() {
    let mut link = Endpoint::<Tagged, Ring<Message>, true, 2>::default();
    for n in 1..=2 {
        assert_eq!(link.begin(0, 8), Ok(n));
        assert!(link.response(n, n as u8));
    }
    let a = link.begin(0, 8).unwrap();
    let b = link.begin(1, 8).unwrap();
    assert!(link.response(b, 4) && link.response(a, 3));
    assert_eq!(link.begin(1, 8), Err(Error::Busy));
    for n in [1, 2, 4, 3] {
        assert_eq!(link.receive().unwrap().id, n);
    }
    assert_eq!(link.receive(), None);
    assert!(link.begin(0, 8).is_ok() && link.begin(1, 8).is_ok());
}
#[test]
fn late_write_returns_only_to_issuer() {
    let (mut a, mut b) = ([0], [0]);
    let mut x = Channel::<Tagged>::new(&mut a).unwrap();
    let mut y = Channel::<Tagged>::new(&mut b).unwrap();
    let mut old = x.submit().unwrap();
    let mut own = y.submit().unwrap();
    assert!(x.cancel());
    assert!(x.submit().is_err());
    old.bytes()[0] = 99;
    let stopped = y.give_back(old.stop()).unwrap_err();
    assert!(!x.returned() && !y.returned());
    assert!(x.submit().is_err());
    x.give_back(stopped).unwrap();
    assert_eq!(x.poll(), None);
    own.bytes()[0] = 21;
    y.give_back(own.stop()).unwrap();
    assert_eq!(y.advance_device(), Notice::Queued);
    assert_eq!(y.poll(), Some([21]));
    assert!(x.submit().is_ok());
}
#[test]
fn full_staging_preserves_pending_word() {
    let mut p = backend::Storage::default();
    let a = p.put(7).unwrap();
    let b = p.put(8).unwrap();
    let mut d = Delivery::default();
    let mut app = application::App;
    let w = [17, 9, 0, 80];
    assert_eq!(d.poll(|| u32::from_le_bytes(w), &mut app, &mut p), None);
    assert_eq!(p.take(a), Some(7));
    assert_eq!(d.poll(|| panic!(), &mut app, &mut p), Some(w));
    assert_eq!(p.take(b), Some(8));
    assert!(p.put(1).is_some() && p.put(2).is_some());
}
#[test]
fn cancelled_lane_not_reusable_on_stop_alone() {
    let mut buffers = [[0]; 2];
    let mut lanes = control::WithQueue::<2, Shift<Ticket>>::pair(&mut buffers);
    assert!(lanes.command(1, 1, 0) && lanes.command(6, 1, 0));
    assert!(lanes.command(2, 1, 80) && lanes.command(3, 1, 0));
    assert!(!lanes.command(1, 2, 0));
    assert!(lanes.command(4, 1, 0) && lanes.command(1, 2, 0));
    assert!(!lanes.command(4, 1, 0));
    assert_eq!(lanes.take(1), None);
}
