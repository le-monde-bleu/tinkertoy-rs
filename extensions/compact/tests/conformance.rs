use tt_compact::*;
use tt_event::events::Registry;
use tt_execution::{
    composition::*,
    runtime::{Sensor, Valve},
};
use tt_memory::{
    heap::{Heap, StackPool},
    memory::Constant,
};
type Stock<S> = Managed<S, Registry<4>>;
type Alt<S> = Counted<S, Slots<4>>;
type High = Scan<Priority, true>;
type Fifo = Scan<Arrival, false>;

fn compare<A: Controller<4>, D: Dispatcher<4>, B: Controller<4>, E: Dispatcher<4>>() {
    let mut seed = 19u32;
    for _ in 0..128 {
        let entries = [1, 11, 22, 33];
        let (mut a, mut b) = (A::new(entries), B::new(entries));
        for step in 1..=256 {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let id = Id(((seed >> 12) % 5) as u8);
            match seed >> 28 {
                0..=6 => assert_eq!(D::post(&mut a, id, step * 8), E::post(&mut b, id, step * 8)),
                7..=11 => {
                    let x = a.complete();
                    let y = b.complete();
                    assert_eq!(x, y);
                    if let Some((_, Some(k))) = x {
                        assert_eq!(D::resume(&a, k), E::resume(&b, k))
                    }
                }
                12 => assert_eq!(a.remove(id), b.remove(id)),
                _ => assert_eq!(a.replace(id, step % 13), b.replace(id, step % 13)),
            }
            for k in (0..=4).map(Id) {
                assert_eq!(a.entry(k), b.entry(k));
                assert_eq!(a.busy(k), b.busy(k));
                assert!(!b.busy(k) || b.entry(k).is_some());
            }
        }
    }
}
#[test]
fn complete_sets() {
    compare::<Stock<Sensor>, Direct, Alt<High>, Eager>();
    compare::<Stock<Valve>, Direct, Alt<Fifo>, Eager>();
}
#[test]
fn independent_swaps() {
    compare::<Stock<Sensor>, Direct, Stock<High>, Direct>();
    compare::<Stock<Sensor>, Direct, Managed<Sensor, Slots<4>>, Direct>();
    compare::<Stock<Sensor>, Direct, Counted<Sensor, Registry<4>>, Direct>();
    compare::<Stock<Sensor>, Direct, Stock<Sensor>, Eager>();
}
fn check_busy<C: Controller<4>, D: Dispatcher<4>>() {
    let mut c = C::new([1, 11, 22, 33]);
    assert_eq!(D::post(&mut c, Id(3), 80), Ok(Some(33)));
    for _ in 0..4 {
        assert_eq!(D::post(&mut c, Id(1), 40), Ok(None))
    }
    assert_eq!(D::post(&mut c, Id(2), 40), Err(Id(2)));
    assert!(!c.busy(Id(2)));
    for i in [1, 3] {
        assert_eq!(c.remove(Id(i)), Err(RegisterError::Busy))
    }
    c.replace(Id(1), 42).unwrap();
    for _ in 0..4 {
        assert_eq!(c.complete(), Some((80, Some(Id(1)))));
        assert_eq!(D::resume(&c, Id(1)), 42);
        assert_eq!(c.remove(Id(1)), Err(RegisterError::Busy));
    }
    assert_eq!(c.complete(), Some((80, None)));
    c.remove(Id(1)).unwrap();
    assert_eq!(D::post(&mut c, Id(1), 80), Err(Id(1)));
    assert_eq!(c.complete(), None);
}
#[test]
fn busy_removal_and_capacity() {
    check_busy::<Stock<Sensor>, Direct>();
    check_busy::<Alt<High>, Eager>();
    check_busy::<Stock<Valve>, Direct>();
    check_busy::<Alt<Fifo>, Eager>();
}
fn next<P: Order>() -> Id {
    let mut s = Scan::<P, false>::default();
    for id in [1, 2, 3] {
        s.post(Id(id), 64).unwrap();
    }
    s.complete().unwrap().1.unwrap()
}
#[test]
fn policy_only() {
    assert_eq!(next::<Arrival>(), Id(2));
    assert_eq!(next::<Priority>(), Id(3));
}

#[repr(align(8))]
struct Space([u8; 160]);
fn pool<'a, P: StackPool<'a, 64>>(a: &'a mut Space, b: &'a mut Space) {
    let mut x = P::open(&mut a.0).unwrap();
    let mut y = P::open(&mut b.0).unwrap();
    assert!(x.initialize::<()>(|_| None).is_none());
    let (one, at) = x.initialize(Some).unwrap();
    assert_eq!(at, 16);
    let two = x.reserve().unwrap();
    assert_eq!(P::offset(&two), 96);
    assert!(x.reserve().is_none());
    let returned = y.release(one).err().unwrap();
    assert!(x.release(returned).is_ok());
    assert_eq!(P::offset(&x.reserve().unwrap()), 16);
    assert!(x.release(two).is_ok());
}
#[test]
fn rollback_foreign_release_and_reuse() {
    pool::<Heap<Constant<8>>>(&mut Space([0; 160]), &mut Space([0; 160]));
    pool::<Bitmap<64>>(&mut Space([0; 160]), &mut Space([0; 160]));
}

// Keep the thread scheduler fixed and swap its storage and task metadata separately.
use tt_memory::memory::{Allocator, Exact, Fixed};
use tt_scheduler::scheduler::{Fits, Multi, Ready, RoundRobin, State};
use tt_task::controller::{Controller as Threads, Failure, Properties};

#[derive(Default)]
struct ArrayQueue {
    ids: [usize; 3],
    len: usize,
}
impl Fits<3, 1> for ArrayQueue {}
impl Ready for ArrayQueue {
    fn top(&self) -> Option<(usize, usize)> {
        self.ids[..self.len].first().map(|&i| (0, i))
    }
    fn remove(&mut self, l: usize, id: usize) {
        assert_eq!(l, 0);
        let at = self.ids[..self.len].iter().position(|&k| k == id).unwrap();
        self.ids.copy_within(at + 1..self.len, at);
        self.len -= 1;
    }
    fn push(&mut self, l: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        assert_eq!(l, 0);
        let pos = self.ids[..self.len]
            .iter()
            .position(|&tail| before(l, id, tail))
            .unwrap_or(self.len);
        self.ids.copy_within(pos..self.len, pos + 1);
        self.ids[pos] = id;
        self.len += 1;
    }
}
struct Mirror(u8, State);
impl Properties for Mirror {
    const MIRROR: bool = true;
    fn build(id: u8, _: u8) -> Option<Self> {
        Some(Self(id, State::Ready))
    }
    fn update(&mut self, s: State, _: u8, _: Option<u16>) {
        self.1 = s
    }
}
fn trace<Q: Fits<3, 1>, T: Properties>(
    s: Multi<3, 1, false, RoundRobin, Q>,
    inspect: fn(&T, u8, State),
) {
    let mut c =
        Threads::<Fixed<64>, Exact, 3, 1, false, _, T>::assemble(Allocator::new(Fixed::new(3)), s);
    assert_eq!(c.create(64, 0, |_| None), Err(Failure::InvalidEntry));
    assert!(c.current().is_none() && c.get(0).is_none());
    for i in 0..3 {
        assert_eq!(c.create(64, 0, |b| Some(b.offset() + 8)), Ok(i));
    }
    for (i, s) in [(0, State::Running), (1, State::Ready), (2, State::Ready)] {
        inspect(&c.get(i).unwrap().properties, i as u8, s);
    }
    c.block().unwrap();
    assert_eq!(c.current(), Some(1));
    inspect(&c.get(0).unwrap().properties, 0, State::Blocked);
    c.wake(0).unwrap();
    c.yield_now();
    assert_eq!(c.current(), Some(2));
    for i in [2, 0, 1] {
        assert_eq!(c.current(), Some(i));
        c.terminate().unwrap();
        assert!(c.get(i).is_none())
    }
    assert_eq!(c.terminate(), Err(Failure::NotRunnable));
    assert_eq!(c.create(64, 0, |b| Some(b.offset() + 8)), Ok(0));
}
#[test]
fn independent_queue_and_attributes() {
    let inspect = |m: &Mirror, id, state| assert_eq!((m.0, m.1), (id, state));
    trace(Multi::new(2), inspect);
    trace(
        Multi::assemble(2, RoundRobin, ArrayQueue::default()),
        inspect,
    );
    trace(
        Multi::assemble(2, RoundRobin, ArrayQueue::default()),
        |s: &State, _, state| assert_eq!(*s, state),
    );
}
