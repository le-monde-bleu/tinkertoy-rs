#![forbid(unsafe_code)]
#![cfg(test)]
#[path = "../../../../tests/modules.rs"]
mod inbox;
use tinkertoy_rs::{
    interaction::{Endpoint, Error, Message, ResultKind},
    modules::{Job, Sampler},
    request::Ring,
    transfer::{Notice, OneShot, Tagged},
};
#[test]
fn pipeline() {
    assert_eq!(
        application::run::<
            table::Sparse,
            fifo::Circular<Job, 2>,
            pool::Bitmap<2>,
            fixed::Fixed<scan::Scan>,
        >(),
        42
    );
    let mut bytes = [0];
    let mut c =
        Sampler::<OneShot, Ring<()>, { u32::MAX }, fixed::Fixed<scan::Scan>>::new(&mut bytes);
    for v in [17, 25] {
        assert_eq!(c.state().0, 1);
        c.start().unwrap();
        assert_eq!(c.state().0, 0);
        assert!(
            c.start().is_err()
                && !c.release()
                && c.write(v)
                && c.stop()
                && !c.write(99)
                && c.release()
                && !c.release()
        );
        assert!(c.signal() == Notice::Queued);
        assert!(c.dispatch(|ch, x| {
            assert_eq!(ch.state().0, 1);
            assert_eq!(x, v)
        }));
        assert!(!c.dispatch(|_, _| panic!()));
    }
}
#[test]
fn edge_retry() {
    let mut bytes = [[0]; 2];
    let mut s = control::Sessions::pair(&mut bytes);
    for (op, v) in [(1, 0), (2, 42), (5, 0), (3, 0), (4, 0)] {
        assert!(s.command(op, 1, v))
    }
    assert_eq!(s.try_consume(1, |_| None::<u8>), None);
    assert!(!s.command(1, 2, 0));
    assert_eq!(s.take(1), Some(42));
    assert_eq!(s.take(1), None);
    assert!(s.command(1, 2, 0));
    assert!(!s.command(2, 1, 70));
    assert!(s.command(6, 2, 0));
    assert!(!s.command(4, 2, 0));
    assert!(!s.command(1, 3, 0));
    assert!(s.command(3, 2, 0) && s.command(4, 2, 0));
    assert_eq!(s.take(2), None);
    assert!(s.command(1, 3, 0));
}
#[test]
fn sampler_timeout() {
    let mut e = Endpoint::<Tagged, Ring<Message>, true, 2>::default();
    assert_eq!(e.begin(0, 0), Err(Error::Invalid));
    assert_eq!(e.begin(0, 2), Ok(1));
    e.tick();
    assert!(e.receive().is_none());
    e.tick();
    assert_eq!(e.begin(0, 2), Ok(2));
    assert!(!e.response(1, 99));
    assert!(e.response(2, 42));
    assert!(!e.cancel(0, 2));
    for (id, result) in [(1, ResultKind::Timeout), (2, ResultKind::Data(42))] {
        assert_eq!(
            e.receive(),
            Some(Message {
                client: 0,
                id,
                result
            })
        );
    }
    assert_eq!(e.receive(), None);
}
