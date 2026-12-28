#![forbid(unsafe_code)]
#![cfg(test)]
use std::{cell::RefCell, hint::black_box};
use tinkertoy_rs::{
    events::{RegisterError, Registry},
    modules::*,
    request::Shift,
    runtime::Id,
};
thread_local! { static LOG: RefCell<Vec<(&'static str,usize)>> = const { RefCell::new(Vec::new()) }; }

struct Observed<C>(C);
impl<C: Tasks> Observed<C> {
    fn mark(&self, event: &'static str) {
        LOG.with(|log| log.borrow_mut().push((event, self.0.running())));
    }
}
impl<C: Tasks> Tasks for Observed<C> {
    fn boot() -> Self {
        let x = Self(C::boot());
        x.mark("boot");
        x
    }
    fn suspend(&mut self) {
        self.0.suspend();
        self.mark("block");
    }
    fn resume(&mut self) {
        self.0.resume();
        self.mark("wake");
    }
    fn running(&self) -> usize {
        self.0.running()
    }
    fn replace(&mut self) {
        panic!("unexpected replacement")
    }
}
type Fixed = fixed::Fixed<scan::Scan>;
fn trace<C: Tasks, S: Stage<Observed<C>>>(input: &[u8]) -> Vec<u8> {
    let mut storage = S::Storage::default();
    let mut step = S::bind(&mut storage);
    let mut values = vec![];
    for &x in input {
        values.push(step.process(black_box(x)));
    }
    let mut expected = vec![("boot", 1)];
    for _ in input {
        expected.extend([("block", 0), ("wake", 1)]);
    }
    assert_eq!(LOG.with(|l| l.take()), expected);
    values
}
fn compare<C: Tasks>() {
    let mut data = vec![17, 25, 0, 255, 255, 0];
    data.extend((0..32u8).map(|i| i.wrapping_mul(133)));
    assert_eq!(trace::<C, ChannelStage>(&data), data);
    assert_eq!(trace::<C, InlineStage>(&data), data);
    assert!(trace::<C, InlineStage>(&[]).is_empty());
    assert!(trace::<C, ChannelStage>(&[]).is_empty());
}
#[test]
fn fixed_order() {
    compare::<Fixed>()
}
#[test]
fn dynamic_order() {
    compare::<Dynamic>()
}
#[test]
fn entry() {
    assert_eq!(
        application::run::<table::Sparse, fifo::Circular<Job, 2>, pool::Bitmap<2>, Fixed>(),
        42
    );
    assert_eq!(
        application::run_with::<
            table::Sparse,
            fifo::Circular<Job, 2>,
            pool::Bitmap<2>,
            Fixed,
            InlineStage,
        >(),
        42
    );
    assert_eq!(
        application::run_with::<Registry<3>, Shift<Job>, Slots, Dynamic, InlineStage>(),
        42
    );
}
fn retry<S: Stage<Fixed>>() {
    let mut storage = S::Storage::default();
    let mut step = S::bind(&mut storage);
    let mut queue = Inbox::<table::Sparse, fifo::Circular<Job, 1>, Slots>::default();
    let id = Id(1);
    assert_eq!(queue.receive(), None);
    assert_eq!(queue.post(id, 1), Err(Rejected::Missing));
    queue.bind(id, 1).unwrap();
    queue.post(id, 254).unwrap();
    assert_eq!(queue.remove(id), Err(RegisterError::Busy));
    queue.bind(id, 2).unwrap();
    for _ in 0..3 {
        assert_eq!(queue.post(id, 3), Err(Rejected::Queue));
    }
    let (entry, x) = queue.receive().unwrap();
    assert_eq!((entry, step.process(x)), (2, 254));
    queue.post(id, 0).unwrap();
    assert_eq!(step.process(queue.receive().unwrap().1), 0);
    queue.remove(id).unwrap();
    let mut pool = Inbox::<Registry<3>, Shift<Job>, pool::Bitmap<1>>::default();
    pool.bind(id, 1).unwrap();
    pool.post(id, 33).unwrap();
    assert_eq!(pool.post(id, 44), Err(Rejected::Storage));
    assert_eq!(step.process(pool.receive().unwrap().1), 33);
    pool.post(id, 44).unwrap();
    assert_eq!(step.process(pool.receive().unwrap().1), 44);
    assert_eq!(pool.receive(), None);
    pool.remove(id).unwrap();
}
#[test]
fn rollback() {
    retry::<ChannelStage>();
    retry::<InlineStage>();
}
