#![forbid(unsafe_code)]
#[path = "pool.rs"]
mod pool;
use tt_irrigation::{FrameSink, Readers};
use tt_modules::{
    scheduler::{assembly::Fifo, Fits, Ready},
    task::*,
};

fn baseline() {
    let mut r = baseline::Readers::default();
    r.start();
    for _ in 0..3 {
        r.block()
    }
    r.drain(|| Some(42));
    assert_eq!(r.word(1, 0), Some(0x2a2a2a2a));
    assert_eq!(r.word(2, 0), None);
    assert_eq!(r.word(1, 8), None);
    r.block();
    assert_eq!(r.word(1, 0), None);
    println!("P10.16: current complete word OK; other reader, out of range and blocked rejected");
}
fn send(id: usize, b: u8) {
    let mut w = pool::reserve(id).unwrap();
    assert!(pool::reserve(id).is_none());
    for n in 1..=32 {
        assert_eq!(w.push(b), n == 32);
        assert!(pool::take(id as u32).is_none());
    }
    w.publish();
}
fn reuse() {
    send(1, 11);
    let delayed = 1;
    assert_eq!(pool::take(1).unwrap().0, [11; 32]);
    assert!(pool::take(delayed).is_none());
    send(1, 22);
    assert_eq!(pool::take(delayed).unwrap().0, [22; 32]);
    assert!(pool::take(1).is_none());
    println!("E1 private API: reserve twice/early read/repeat before reuse rejected; delayed slot 1 takes B=22 after A=11, B then sees None");
}
struct Sink<const N: usize>(usize);
impl<const N: usize> FrameSink for Sink<N> {
    fn push(&mut self, _: u8) -> bool {
        self.0 += 1;
        self.0 == N
    }
    fn publish(self) {
        assert_eq!(self.0, N)
    }
}
fn first_wake<B: FrameSink>(make: impl Fn(usize) -> B) -> usize {
    let mut q = Readers::default();
    q.start();
    for id in 1..=3 {
        q.block(make(id))
    }
    for n in 1..=32 {
        let mut one = Some(1);
        q.drain(|| one.take());
        if q.current() != 0 {
            return n;
        }
    }
    panic!()
}
#[derive(Default)]
struct Sticky(Fifo<2>);
impl Ready for Sticky {
    fn top(&self) -> Option<(usize, usize)> {
        self.0.top()
    }
    fn push(&mut self, l: usize, i: usize, f: fn(usize, usize, usize) -> bool) {
        self.0.push(l, i, f)
    }
    fn remove(&mut self, _: usize, _: usize) {} // injected stale member
}
impl Fits<2, 1> for Sticky {}
fn stale<Q: Default + Fits<2, 1>>() -> bool {
    let mut q = Q::default();
    q.push(0, 1, |_, _, _| false);
    assert_eq!(q.top(), Some((0, 1)));
    q.remove(0, 1);
    q.top().is_some()
}
fn retire(honor_last: bool) {
    let mut c = Controller::<_, 1>::default();
    c.create(
        |slot| {
            Ok::<_, ()>(Task::new(
                Recyclable {
                    slot,
                    allocation: (),
                },
                Packed::new(0, 0, State::Ready).unwrap(),
                (),
            ))
        },
        |_, _| true,
    )
    .unwrap();
    c.transition(0, State::Running).unwrap();
    assert!(c.retire(0, |_, _| true, drop).is_err());
    c.transition(0, State::Blocked).unwrap();
    let mut saved_live = true;
    let mut released = false;
    let result = c.retire(0, |_, _| !honor_last || !saved_live, |_| released = true);
    assert_eq!(result.is_ok(), !honor_last);
    assert_eq!(released && saved_live, !honor_last);
    if honor_last {
        saved_live = false;
        c.retire(0, |_, _| !saved_live, drop).unwrap();
    }
    assert!(c.retire(0, |_, _| true, drop).is_err());
}
fn main() {
    baseline();
    reuse();
    assert_eq!(first_wake(|i| pool::reserve(i).unwrap()), 32);
    assert_eq!(first_wake(|_| Sink::<1>(0)), 1);
    println!("E1 Readers: replace Writer with Sink<1>, same byte stream, first wake 32 -> 1");
    assert!(!stale::<Fifo<2>>());
    assert!(stale::<Sticky>());
    println!("Ready: push(1), top, remove(1), top -> None vs stale 1");
    retire(true);
    retire(false);
    println!("Controller: running and double retire rejected; blocked + premature withdraw=true finalizes while modeled save outstanding");
}
