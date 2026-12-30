#![forbid(unsafe_code)]
#[path = "../src/gateway/pool.rs"]
mod pool;
use tt_irrigation::{FrameSink, Readers, READERS};

#[test]
fn unique_publication_and_reuse() {
    assert!(pool::reserve(0).is_none() && pool::reserve(READERS + 1).is_none());
    assert!(pool::take(0).is_none() && pool::take(u32::MAX).is_none());
    let mut w = pool::reserve(1).unwrap();
    assert!(pool::reserve(1).is_none());
    for b in 0..32 {
        assert!(pool::take(1).is_none());
        assert_eq!(w.push(b), b == 31);
    }
    assert!(pool::take(1).is_none());
    w.publish();
    assert!(pool::reserve(1).is_none());
    let frame = pool::take(1).unwrap();
    assert!(pool::take(1).is_none());
    let mut w = pool::reserve(1).unwrap();
    for _ in 0..32 {
        w.push(255);
    }
    w.publish();
    assert_eq!(pool::take(1).unwrap().0, [255; 32]);
    assert_eq!(frame.0, core::array::from_fn(|i| i as u8));
}

#[test]
fn interleaved_producer_and_consumer() {
    let t = std::thread::spawn(|| {
        for i in 0..16 {
            let mut w = loop {
                if let Some(w) = pool::reserve(2) {
                    break w;
                }
                std::thread::yield_now();
            };
            for j in 0..32 {
                w.push(i + j);
            }
            w.publish();
        }
    });
    for i in 0..16 {
        let frame = loop {
            if let Some(f) = pool::take(2) {
                break f;
            }
            std::thread::yield_now();
        };
        assert_eq!(frame.0, core::array::from_fn(|j| i + j as u8));
    }
    t.join().unwrap();
}

#[test]
fn two_consumers_only_one_claims() {
    let mut w = pool::reserve(3).unwrap();
    for i in 0..32 {
        w.push(i);
    }
    w.publish();
    let a = std::thread::spawn(|| pool::take(3).is_some());
    let b = pool::take(3).is_some();
    assert_ne!(a.join().unwrap(), b);
}

#[test]
fn replace_sink_and_apply_backpressure() {
    use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
    static ORDER: AtomicUsize = AtomicUsize::new(0);
    struct Pair(usize, u8);
    impl FrameSink for Pair {
        fn push(&mut self, byte: u8) -> bool {
            assert_eq!(byte, self.1);
            self.1 += 1;
            self.1 == 2
        }
        fn publish(self) {
            assert_eq!(self.1, 2);
            assert_eq!(ORDER.fetch_add(1, SeqCst) + 1, self.0);
        }
    }
    let mut q = Readers::default();
    q.start();
    for id in 1..=READERS {
        assert_eq!(q.current(), id);
        q.block(Pair(id, 0));
    }
    let mut first = Some(0);
    q.drain(|| first.take());
    assert_eq!(q.current(), 0);
    let mut rest = [1, 0, 1, 0, 1, 99].into_iter();
    q.drain(|| rest.next());
    assert_eq!(rest.next(), Some(99));
    assert_eq!(ORDER.load(SeqCst), READERS);
    assert_eq!(q.current(), 1);
}
