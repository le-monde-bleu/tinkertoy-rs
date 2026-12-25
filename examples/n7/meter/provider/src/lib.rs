#![no_std]
#![forbid(unsafe_code)]
use native_requests::{assembly::assemble, Reading, SingleFlight};
use tinkertoy_rs::{modules::Pool, request::Queue};

// FIFO: tail points to the next vacancy. No overwrite on refusal.
pub struct Duo<T> {
    slots: [Option<T>; 2],
    tail: usize,
    used: usize,
}
impl<T> Default for Duo<T> {
    fn default() -> Self {
        Self {
            slots: [None, None],
            tail: 0,
            used: 0,
        }
    }
}
impl<T: Copy> Queue<T> for Duo<T> {
    fn push(&mut self, x: T) -> bool {
        if self.used == 2 {
            return false;
        }
        self.slots[self.tail] = Some(x);
        self.tail ^= 1;
        self.used += 1;
        true
    }
    fn pop(&mut self) -> Option<T> {
        if self.used == 0 {
            return None;
        }
        let i = (self.tail + self.used) & 1;
        self.used -= 1;
        self.slots[i].take()
    }
}
#[derive(Default)]
pub struct HighFirst([Option<u8>; 2]);
impl Pool for HighFirst {
    fn put(&mut self, v: u8) -> Option<usize> {
        let i = self.0.iter().rposition(Option::is_none)?;
        self.0[i] = Some(v);
        Some(i)
    }
    fn take(&mut self, i: usize) -> Option<u8> {
        self.0.get_mut(i)?.take()
    }
}
#[cfg(feature = "queue")]
pub type Buffer<T> = Duo<T>;
#[cfg(not(feature = "queue"))]
pub type Buffer<T> = tinkertoy_rs::request::Ring<T>;
#[cfg(feature = "pool")]
pub type Store = HighFirst;
#[cfg(not(feature = "pool"))]
pub type Store = tinkertoy_rs::modules::Slots;

/// Reject a cancelled acquisition, then take two ordered observations.
pub fn acquire() -> [u8; 2] {
    let mut dev = assemble::<SingleFlight<Buffer<Reading>>>();
    assert!(dev.start(99));
    assert!(dev.cancel().0);
    for _ in 0..3 {
        dev.tick();
    }
    assert!(dev.deliver().is_none());
    let mut values = core::hint::black_box([58, 83]);
    for x in &mut values {
        assert!(dev.start(*x));
        for _ in 0..3 {
            dev.tick();
        }
        *x = dev.deliver().unwrap();
    }
    values
}
/// Report a rising threshold crossing and the actual rise in degrees.
pub fn evaluate([before, after]: [u8; 2]) -> u8 {
    let alarm = before < 80 && after >= 80;
    (u8::from(alarm) << 7) | after.saturating_sub(before)
}
#[test]
fn exercise() {
    let mut q = Duo::default();
    assert!(q.push(3) && q.push(4) && !q.push(9));
    assert_eq!(q.pop(), Some(3));
    assert!(q.push(8));
    assert_eq!([q.pop(), q.pop(), q.pop()], [Some(4), Some(8), None]);
    let mut p = HighFirst::default();
    assert_eq!([p.put(8), p.put(9), p.put(10)], [Some(1), Some(0), None]);
    assert_eq!(
        [p.take(1), p.take(1), p.take(99), p.take(0)],
        [Some(8), None, None, Some(9)]
    );
    assert_eq!(evaluate(acquire()), 153);
    assert_eq!(evaluate([81, 79]), 0);
    assert_eq!(evaluate([79, 80]), 129);
}
