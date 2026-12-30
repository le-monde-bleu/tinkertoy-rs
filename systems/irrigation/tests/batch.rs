#![forbid(unsafe_code)]
use tt_irrigation::{ReaderSet, READERS};
use tt_modules::services::pool::{Error, Pool, Writer};
enum Domain {}

#[test]
fn identity_and_loss() {
    let p = Pool::<Domain, 2, 1>::new();
    let other = Pool::<Domain, 2, 1>::new();
    let mut a = p.attach(0).unwrap();
    let mut b = p.attach(1).unwrap();
    let mut c = other.attach(0).unwrap();
    assert!(p.attach(2).is_none() && p.attach(0).is_none());
    assert!(p.grant(0, 0).is_none());
    let t = a.request().unwrap();
    let u = b.request().unwrap();
    let v = c.request().unwrap();
    assert!(p.grant(2, 0).is_none() && p.grant(0, 1).is_none());
    for (pool, i, byte) in [(&p, 0, 1), (&p, 1, 2), (&other, 0, 3)] {
        let mut w = pool.grant(i, 0).unwrap();
        assert!(w.push(byte) && !w.push(4));
        assert!(w.publish().is_ok());
    }
    assert_eq!(a.request().err(), Some(Error::Busy));
    assert!(b.take(t).is_none() && c.take(t).is_none());
    assert_eq!(a.take(t), Some([1]));
    assert_eq!(b.take(u), Some([2]));
    assert_eq!(c.take(v), Some([3]));
    assert!(a.take(t).is_none());
    let next = a.request().unwrap();
    assert!(p.grant(0, t.sequence()).is_none());
    let mut w = p.grant(0, next.sequence()).unwrap();
    assert!(w.push(9) && w.publish().is_ok());
    assert!(a.take(t).is_none());
    assert_eq!(a.take(next), Some([9]));
    let lost = b.request().unwrap();
    assert!(p.grant(1, lost.sequence()).is_some());
    assert!(p.grant(1, lost.sequence()).is_none());
    assert!(b.take(lost).is_none());
    assert_eq!(b.request().err(), Some(Error::Busy));
}

#[test]
fn concurrent_publish() {
    let p = Pool::<Domain, 1, 4>::new();
    let mut rx = p.attach(0).unwrap();
    let t = rx.request().unwrap();
    let mut w = p.grant(0, t.sequence()).unwrap();
    assert!(w.push(1));
    let mut w = w.publish().err().unwrap();
    assert!(rx.take(t).is_none());
    std::thread::scope(|s| {
        let h = s.spawn(move || {
            for b in 2..=4 {
                assert!(w.push(b));
            }
            assert!(w.publish().is_ok());
        });
        assert!(p.grant(0, 0).is_none());
        let early = rx.take(t);
        h.join().unwrap();
        assert_eq!(early.or_else(|| rx.take(t)), Some([1, 2, 3, 4]));
        assert!(rx.take(t).is_none());
    });
}

#[test]
fn fragments_fifo_backpressure() {
    for cut in 0..32 {
        let p = Pool::<Domain, READERS, 32>::new();
        let mut r = ReaderSet::<Option<Writer<'_, Domain, 32>>>::default();
        r.start();
        let mut clients: [_; READERS] = core::array::from_fn(|i| {
            assert_eq!(r.current(), i + 1);
            let mut rx = p.attach(i).unwrap();
            let t = rx.request().unwrap();
            r.wait_for(Some(p.grant(i, t.sequence()).unwrap()));
            (rx, t)
        });
        let mut bytes = [255, 11, 23, 42].into_iter().flat_map(|b| [b; 32]);
        let mut first = bytes.by_ref().take(cut);
        r.drain(|| first.next());
        assert_eq!(r.current(), 0);
        for (rx, t) in &mut clients {
            assert!(rx.take(*t).is_none());
        }
        r.drain(|| bytes.next());
        assert_eq!(bytes.next(), Some(42));
        for (i, (rx, t)) in clients.iter_mut().enumerate() {
            assert_eq!(r.current(), i + 1);
            assert_eq!(rx.take(*t), Some([[255, 11, 23][i]; 32]));
            let next = rx.request().unwrap();
            r.wait_for(Some(p.grant(i, next.sequence()).unwrap()));
        }
    }
}

// P11's one-byte sink cannot declare completion to the scheduler.
#[test]
fn replacement_does_not_control_wakeup() {
    struct FirstOnly(Option<u8>);
    impl tt_irrigation::Sink<32> for FirstOnly {
        const EMPTY: Self = Self(None);
        fn write(&mut self, offset: usize, b: u8) {
            if offset == 0 {
                self.0 = Some(b);
            }
        }
        fn publish(&mut self) {
            assert_eq!(self.0, Some(7));
        }
    }
    let mut r = ReaderSet::<FirstOnly>::default();
    r.start();
    for _ in 0..READERS {
        r.wait_for(FirstOnly(None));
    }
    for i in 0..32 {
        assert_eq!(r.current(), 0);
        let mut b = Some(7 + i);
        r.drain(|| b.take());
    }
    assert_eq!(r.current(), 1);
}
