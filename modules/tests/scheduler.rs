#![forbid(unsafe_code)]
use std::collections::VecDeque;
use tt_modules::{
    scheduler::{assembly::*, Error::*, Fits, Linked, Multi, Ready, RoundRobin, Rules, State},
    task::{Controller, Packed, Recyclable, Task},
};

// Independent contiguous storage, no per-level links. Stable on ties.
struct Flat<const N: usize> {
    slots: [(usize, usize); N],
    len: usize,
}
impl<const N: usize> Flat<N> {
    fn new() -> Self {
        Self {
            slots: [(0, 0); N],
            len: 0,
        }
    }
    fn members(&self) -> &[(usize, usize)] {
        &self.slots[..self.len]
    }
}
impl<const N: usize, const L: usize> Fits<N, L> for Flat<N> {}
impl<const N: usize> Ready for Flat<N> {
    fn top(&self) -> Option<(usize, usize)> {
        self.members().first().copied()
    }
    fn push(&mut self, l: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        assert!(self.len < N && !self.members().iter().any(|&(_, k)| k == id));
        let at = self
            .members()
            .iter()
            .position(|&(p, k)| p < l || p == l && before(l, id, k))
            .unwrap_or(self.len);
        self.slots.copy_within(at..self.len, at + 1);
        self.slots[at] = (l, id);
        self.len += 1;
    }
    fn remove(&mut self, l: usize, id: usize) {
        let i = self.members().iter().position(|&e| e == (l, id)).unwrap();
        self.slots.copy_within(i + 1..self.len, i);
        self.len -= 1;
    }
}

// Replay N30 tools/acceptance/run.py against a separate FIFO model.
fn fifo<const N: usize, Q: Fits<N, 1>>(storage: Q) {
    let mut s = Multi::<N, 1, false, RoundRobin, Q, (), ()>::with_storage((), RoundRobin, storage);
    let mut q = VecDeque::new();
    let mut steps = 0;
    macro_rules! check {
        ($event:expr) => {{
            let actual = s.send($event).unwrap();
            assert_eq!(actual, q.front().copied());
            for i in 0..N {
                assert_eq!(s.remaining(i), None);
                assert_eq!(
                    s.state(i) == Some(State::Ready),
                    q.iter().skip(1).any(|&k| k == i)
                );
            }
            steps += 1;
        }};
    }
    for i in 0..N {
        q.push_back(i);
        check!(Create(i, 0));
    }
    for _ in 0..3 * N {
        q.rotate_left(1);
        check!(Yield);
        let saved = q.pop_front().unwrap();
        check!(Block);
        q.rotate_left(1);
        check!(Yield);
        q.push_back(saved);
        check!(Wake(saved));
    }
    while q.pop_front().is_some() {
        check!(Terminate);
    }
    assert_eq!(steps, 14 * N);
}
#[test]
fn historical_fifo() {
    fifo::<2, _>(Fifo::default());
    fifo::<4, _>(Fifo::default());
}

fn events<Q: Fits<4, 4>>(storage: Q) {
    let mut s = Multi::<4, 4, true, RoundRobin, Q>::assemble(2, RoundRobin, storage);
    assert_eq!(s.send(Block), Err(Idle));
    assert_eq!(s.send(Create(0, 1)), Ok(Some(0)));
    assert_eq!(s.send(Create(1, 2)), Ok(Some(1)));
    assert_eq!(s.send(Create(2, 2)), Ok(Some(1)));
    assert_eq!(s.send(Create(3, 0)), Ok(Some(1)));
    assert_eq!(s.send(Create(4, 0)), Err(InvalidTask));
    assert_eq!(s.send(Create(2, 2)), Err(WrongState));
    assert_eq!(s.send(Wake(0)), Err(WrongState));
    assert_eq!(s.send(Kill(1)), Err(WrongState));
    assert_eq!(s.send(Priority(2, 4)), Err(InvalidLevel));
    assert_eq!(s.level(2), Some(2));
    assert_eq!(s.send(Tick), Ok(Some(1)));
    assert_eq!(s.remaining(1), Some(1));
    assert_eq!(s.send(Tick), Ok(Some(2)));
    assert_eq!(s.remaining(1), Some(2));
    assert_eq!(s.send(QuantumExpired), Ok(Some(1)));
    assert_eq!(s.send(Block), Ok(Some(2)));
    assert_eq!(s.send(Priority(1, 3)), Ok(Some(2)));
    assert_eq!(s.send(Wake(1)), Ok(Some(1)));
    assert_eq!(s.send(SelfPriority(0)), Ok(Some(2)));
    assert_eq!(s.send(Priority(0, 3)), Ok(Some(0)));
    assert_eq!(s.send(Yield), Ok(Some(0)));
    assert_eq!(s.send(Kill(3)), Ok(Some(0)));
    for next in [Some(2), Some(1), None] {
        assert_eq!(s.send(Terminate), Ok(next));
    }
    for i in 0..4 {
        assert_eq!(s.state(i), Some(State::Vacant));
    }
}

struct LowestId;
impl Rules for LowestId {
    fn before(level: usize, a: usize, b: usize) -> bool {
        level == 1 && a < b
    }
}
fn order<R: Rules, Q: Fits<5, 3>>(rules: R, q: Q) -> [usize; 4] {
    let mut s = Multi::<5, 3, false, R, Q>::assemble(1, rules, q);
    for (id, l) in [(0, 0), (4, 1), (3, 2), (2, 1), (1, 2)] {
        assert_eq!(s.send(Create(id, l)), Ok(Some(0)));
    }
    core::array::from_fn(|_| s.send(Terminate).unwrap().unwrap())
}
#[test]
fn storage_preserves_order_and_comparator_only_changes_one_level() {
    events(Linked::default());
    events(Flat::new());
    assert_eq!(order(RoundRobin, Linked::default()), [3, 1, 4, 2]);
    assert_eq!(order(LowestId, Linked::default()), [3, 1, 2, 4]);
    assert_eq!(order(LowestId, Flat::new()), [3, 1, 2, 4]);
}

#[test]
fn admission_and_withdrawal() {
    let mut c = Controller::<_, 2>::default();
    let mut s = Multi::<2, 2, false>::new(2);
    let build = |p| {
        move |slot| {
            Ok::<_, ()>(Task::new(
                Recyclable {
                    slot,
                    allocation: (),
                },
                Packed::new(slot, p, State::Ready).unwrap(),
                (),
            ))
        }
    };
    assert!(c
        .create(build(2), |k, t| create_ranked(&mut s, k, t).is_ok())
        .is_err());
    assert!(c.get(0).is_none());
    assert_eq!(s.current(), None);
    for p in 0..2 {
        let slot = c
            .create(build(p), |k, t| create_ranked(&mut s, k, t).is_ok())
            .unwrap();
        if s.current() == Some(slot) {
            c.transition(slot, State::Running).unwrap();
        }
    }
    assert_eq!(s.current(), Some(0));
    assert!(c.create::<()>(|_| panic!(), |_, _| panic!()).is_err());
    c.retire(1, |k, _| s.send(Kill(k)).is_ok(), |_| {}).unwrap();
    for i in 0..2 {
        assert_eq!(
            s.state(i),
            Some(
                c.get(i)
                    .map_or(State::Vacant, tt_modules::task::Status::state)
            )
        );
    }
}
