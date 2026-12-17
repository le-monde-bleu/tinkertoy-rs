use tinkertoy_rs::{
    attributes::*,
    events::*,
    heap::*,
    kernel::Priority,
    memory::Constant,
    runtime::*,
    scheduler::{Event::*, Multi, Rules, State},
    task::{Chain, Init},
};
#[test]
fn arm_heap_first_fit_and_two_way_merge() {
    let mut bytes = [0xa5; 256];
    let mut second = [0; 256];
    let mut h = Heap::<Constant<8>>::new(&mut bytes).unwrap();
    let mut other = Heap::<Constant<8>>::new(&mut second).unwrap();
    let left = h.allocate(17).unwrap();
    let middle = h.allocate(25).unwrap();
    let right = h.allocate(128).unwrap();
    assert_eq!(
        [left.offset(), middle.offset(), right.offset()],
        [16, 56, 104]
    );
    assert!(other.bytes(&middle).is_none());
    let middle = other.free(middle).unwrap_err();
    assert_eq!(h.bytes(&left).unwrap().len(), 24);
    h.bytes(&middle).unwrap().fill(0xff);
    h.free(left).unwrap();
    h.free(right).unwrap();
    h.free(middle).unwrap();
    let whole = h.allocate(240).unwrap();
    assert_eq!(h.bytes(&whole).unwrap().len(), 240);
    assert!(h.allocate(1).is_none());
    h.free(whole).unwrap();
    assert!(h.allocate(usize::MAX).is_none());
    let almost = h.allocate(224).unwrap();
    assert_eq!(h.bytes(&almost).unwrap().len(), 240);
}
#[test]
fn packed_task_properties() {
    assert_eq!(core::mem::size_of::<Packed>(), 1);
    for id in 0..16 {
        for level in 0..4 {
            let p = Packed::new(id, level, State::Ready).unwrap();
            let mut q = Chain(SetState(State::Blocked), SetLevel(3 - level))
                .init(p)
                .unwrap();
            assert_eq!(
                (q.id(), q.priority(), q.state()),
                (id, 3 - level, State::Blocked)
            );
            assert!(!q.set_level(4));
            assert_eq!(q.priority(), 3 - level);
        }
    }
    assert!(Packed::new(16, 0, State::Ready).is_none());
}
#[test]
fn registration_protects_suspended_and_waiting_events() {
    let mut r = Registry::new([100, 101, 102, 103]);
    let mut s = Sensor::new();
    for i in [1, 3, 2] {
        s.post(Id(i), 800).unwrap();
    }
    for i in [1, 2, 3] {
        assert_eq!(
            r.unregister(Id(i), |id| s.busy(id)),
            Err(RegisterError::Busy)
        );
    }
    for _ in 0..3 {
        s.complete().unwrap();
    }
    r.unregister(Id(2), |id| s.busy(id)).unwrap();
    assert_eq!(r.lookup(Id(2)), None);
    r.register(Id(2), 105).unwrap();
    assert_eq!(r.lookup(Id(2)), Some(105));
    assert!(r.register(Id(0), 1).is_err());
    assert!(r.register(Id(4), 1).is_err());
}
#[derive(Default)]
struct Feedback {
    insertions: u8,
    selections: u8,
}
impl Rules for Feedback {
    fn before(l: usize, new: usize, old: usize) -> bool {
        l == 1 && new < old
    }
    fn demote(_: usize) -> bool {
        true
    }
    fn quantum(l: usize, _: u16) -> u16 {
        if l == 2 {
            1
        } else {
            2
        }
    }
    fn tick(l: usize) -> bool {
        l != 0
    }
    fn preempt(e: tinkertoy_rs::scheduler::Event, default: bool) -> bool {
        !matches!(e, Wake(_)) && default
    }
    fn on_ready(&mut self, _: usize) {
        self.insertions += 1
    }
    fn on_next(&mut self, _: usize) {
        self.selections += 1
    }
}
#[test]
fn feedback_and_per_level_order() {
    let mut s = Multi::<4, 3, true, Feedback>::with_rules(10, Feedback::default());
    for id in [3, 2, 1] {
        s.handle(Create(id, 1)).unwrap();
    }
    assert_eq!(s.handle(Create(0, 2)), Ok(Some(0)));
    assert_eq!(s.handle(Block), Ok(Some(1)));
    assert_eq!(s.handle(Wake(0)), Ok(Some(1)));
    assert_eq!(s.handle(Yield), Ok(Some(0)));
    assert_eq!(s.handle(Tick), Ok(Some(0)));
    assert_eq!(s.level(0), Some(1));
    assert_eq!(s.handle(Tick), Ok(Some(0)));
    assert_eq!(s.handle(Tick), Ok(Some(1)));
    assert_eq!(s.level(0), Some(0));
    assert!(s.rules.insertions > s.rules.selections);
}
