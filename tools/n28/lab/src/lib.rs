#![forbid(unsafe_code)]
#![cfg(test)]
mod model;
mod strong;
use control::{ClosedSession, Session};
use tinkertoy_rs::{
    interaction::{CleanSession, Endpoint, Message, ResultKind},
    modules::{Job, Pool, Stage, Step},
    request::{Queue, Ring},
    transfer::{Channel, Notice, Tagged},
};
type Jobs = fifo::Circular<u8, 2>;
type Storage = pool::Bitmap<2>;
type Controller = fixed::Fixed<scan::Scan>;
type Method = tinkertoy_rs::modules::ChannelStage;
type Wire = Tagged;
type Peer = CleanSession;
const REPLY: u16 = 1;

#[test]
fn fifo_order() {
    let mut q = Jobs::default();
    assert!(q.push(8) && q.push(9) && !q.push(10));
    assert_eq!((q.pop(), q.pop(), q.pop()), (Some(8), Some(9), None));
}
#[test]
fn reuse() {
    let mut p = Storage::default();
    let i = p.put(7).unwrap();
    let j = p.put(2).unwrap();
    assert_ne!(i, j);
    assert!(p.put(4).is_none());
    assert_eq!((p.take(j), p.take(j), p.take(i)), (Some(2), None, Some(7)));
}
#[test]
fn inbox() {
    let mut p = Storage::default();
    let mut q = Jobs::default();
    for x in [7, 9] {
        assert!(q.push(p.put(x).unwrap() as u8));
    }
    for x in [7, 9] {
        assert_eq!(p.take(q.pop().unwrap() as usize), Some(x));
    }
}
#[test]
fn stage() {
    let mut mem = <Method as Stage<Controller>>::Storage::default();
    let mut t = <Method as Stage<Controller>>::bind(&mut mem);
    for n in [0, 1, 200] {
        assert_eq!(t.process(n), n)
    }
}
#[test]
fn pipeline() {
    assert_eq!(
        application::run_with::<table::Sparse, JobQueue, Storage, Controller, Method>(),
        42
    );
}
type JobQueue = fifo::Circular<Job, 2>;
#[test]
fn protocol() {
    let mut e = Endpoint::<Wire, Ring<Message>, false, 1>::connect::<Peer>();
    assert_eq!(e.begin(0, 1), Ok(1));
    assert!(e.response(REPLY, 5));
    e.tick();
    assert_eq!(e.receive().unwrap().result, ResultKind::Data(5));
    assert!(e.receive().is_none());
}
#[test]
fn joined() {
    protocol();
    inbox();
    pipeline();
    let mut link = Endpoint::<Wire, Ring<Message>, false, 1>::connect::<Peer>();
    let mut storage = Storage::default();
    let mut q = Jobs::default();
    let mut mem = <Method as Stage<Controller>>::Storage::default();
    let mut t = <Method as Stage<Controller>>::bind(&mut mem);
    link.begin(0, 1).unwrap();
    assert!(link.response(REPLY, 25));
    let ResultKind::Data(v) = link.receive().unwrap().result else {
        panic!()
    };
    assert!(q.push(storage.put(v).unwrap() as u8));
    assert_eq!(
        t.process(storage.take(q.pop().unwrap() as usize).unwrap()),
        25
    );
}
fn steps(cmd: &[u8]) {
    let mut m = model::System::default();
    for (k, &v) in cmd.iter().enumerate() {
        let expected = if k + 1 == cmd.len() { 0x40 } else { 0x80 };
        assert_eq!(m.step(v), expected | (v & 15), "step {}", k + 1);
    }
}
#[test]
fn conflict() {
    steps(&[0x29, 0x09, 0x09])
}
#[test]
fn retire() {
    steps(&[0x21, 0x01, 0x31])
}
#[test]
fn early() {
    steps(&[0x51, 0x81])
}
#[test]
fn foreign() {
    let mut x = [0];
    let mut y = [0];
    let mut a = Channel::<Tagged>::new(&mut x).unwrap();
    let mut b = Channel::<Tagged>::new(&mut y).unwrap();
    let w = a.submit().unwrap();
    let _other = b.submit().unwrap();
    assert!(b.give_back(w.stop()).is_err());
}
#[test]
fn pressure() {
    let mut x = [0];
    let mut c = Channel::<Tagged>::new(&mut x).unwrap();
    let _w = c.submit().unwrap();
    for _ in 0..2 {
        assert_eq!(c.advance_device(), Notice::Queued);
    }
    assert_eq!(c.advance_device(), Notice::Backpressure);
}
fn ready() -> ClosedSession<1> {
    let mut s = ClosedSession::default();
    for op in 1..=5 {
        assert!(s.command(op, 1, if op == 2 { 9 } else { 0 }));
    }
    s
}
#[test]
fn duplicate() {
    let mut s = ready();
    assert_eq!(s.try_consume(1, Some), Some((9, 9)));
    assert_eq!(s.try_consume(1, Some), None);
}
#[test]
fn rollback() {
    let mut s = ready();
    assert_eq!(s.try_consume(1, |_| None::<u8>), None);
    assert_eq!(s.try_consume(1, Some), Some((9, 9)));
}
