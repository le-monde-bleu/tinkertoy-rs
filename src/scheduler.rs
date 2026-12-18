//! Optional multilevel FIFO queues for priority round-robin scheduling.
//! Each slot is one task. Linked indices keep total queue storage linear.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State {
    Vacant,
    Ready,
    Running,
    Blocked,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Event {
    Create(usize, usize),
    Terminate,
    Yield,
    Block,
    Wake(usize),
    Kill(usize),
    Priority(usize, usize),
    SelfPriority(usize),
    Tick,
    QuantumExpired,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    InvalidTask,
    InvalidLevel,
    WrongState,
    Idle,
}
#[derive(Clone, Copy)]
struct Slot {
    state: State,
    level: usize,
    remaining: u16,
}
#[derive(Clone, Copy, Default)]
struct Queue {
    head: Option<usize>,
    tail: Option<usize>,
}
pub mod assembly;
use assembly::Selection;
/// Independent per-level ordering, admission and expiry decisions.
pub trait Rules {
    fn before(_level: usize, _new: usize, _queued: usize) -> bool {
        false
    }
    fn quantum(_level: usize, default: u16) -> u16 {
        default
    }
    fn demote(_level: usize) -> bool {
        false
    }
    fn tick(_level: usize) -> bool {
        true
    }
    fn preempt(_event: Event, default: bool) -> bool {
        default
    }
    fn on_ready(&mut self, _id: usize) {}
    fn on_next(&mut self, _id: usize) {}
}
pub struct RoundRobin;
impl Rules for RoundRobin {}
/// A policy owns ready IDs only. top returns (priority, task).
pub trait Ready {
    fn push(&mut self, level: usize, id: usize, before: fn(usize, usize, usize) -> bool);
    fn remove(&mut self, level: usize, id: usize);
    fn top(&self) -> Option<(usize, usize)>;
}
/// Backends promise that all N task IDs and L priority levels fit.
pub trait Fits<const N: usize, const L: usize>: Ready {}
impl<const N: usize, const L: usize> Fits<N, L> for Linked<N, L> {}
pub struct Linked<const N: usize, const L: usize> {
    queues: [Queue; L],
    links: [Option<usize>; N],
}
impl<const N: usize, const L: usize> Ready for Linked<N, L> {
    fn top(&self) -> Option<(usize, usize)> {
        self.queues
            .iter()
            .enumerate()
            .rev()
            .find_map(|(l, q)| q.head.map(|id| (l, id)))
    }
    fn push(&mut self, level: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        let q = &mut self.queues[level];
        if let Some(tail) = q.tail {
            if !before(level, id, tail) {
                self.links[tail] = Some(id);
                q.tail = Some(id);
                return;
            }
        }
        let (mut prev, mut next) = (None, q.head);
        while let Some(i) = next {
            if before(level, id, i) {
                break;
            }
            prev = next;
            next = self.links[i];
        }
        self.links[id] = next;
        if let Some(i) = prev {
            self.links[i] = Some(id)
        } else {
            q.head = Some(id)
        }
        if next.is_none() {
            q.tail = Some(id)
        }
    }
    fn remove(&mut self, level: usize, id: usize) {
        let next = self.links[id];
        let q = &mut self.queues[level];
        let mut prev = None;
        let mut ptr = q.head;
        while let Some(i) = ptr {
            if i == id {
                break;
            }
            prev = ptr;
            ptr = self.links[i];
        }
        if let Some(i) = prev {
            self.links[i] = next
        } else {
            q.head = next
        }
        if q.tail == Some(id) {
            q.tail = prev
        }
        self.links[id] = None;
    }
}
pub struct Multi<
    const N: usize,
    const LEVELS: usize,
    const PREEMPT: bool,
    R = RoundRobin,
    Q = Linked<N, LEVELS>,
> {
    pub rules: R,
    slots: [Slot; N],
    queues: Q,
    running: Option<usize>,
    slice: u16,
}
impl<const N: usize, const L: usize, const P: bool> Multi<N, L, P> {
    pub fn new(slice: u16) -> Self {
        Self::with_rules(slice, RoundRobin)
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules> Multi<N, L, P, R> {
    pub fn with_rules(slice: u16, rules: R) -> Self {
        Self::assemble(
            slice,
            rules,
            Linked {
                queues: [Queue::default(); L],
                links: [None; N],
            },
        )
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules, Q: Ready> Multi<N, L, P, R, Q> {
    pub fn assemble(slice: u16, rules: R, queues: Q) -> Self
    where
        Q: Fits<N, L>,
    {
        assert!(queues.top().is_none());
        assert!(L > 0 && slice > 0);
        Self {
            rules,
            slots: [Slot {
                state: State::Vacant,
                level: 0,
                remaining: 0,
            }; N],
            queues,
            running: None,
            slice,
        }
    }
    pub fn state(&self, id: usize) -> Option<State> {
        self.slots.get(id).map(|s| s.state)
    }
    pub fn current(&self) -> Option<usize> {
        self.running
    }
    fn ready(&mut self, id: usize) {
        self.rules.on_ready(id);
        let level = self.slots[id].level;
        self.queues.push(level, id, R::before);
        self.slots[id].state = State::Ready;
    }
    fn remove(&mut self, id: usize) {
        self.queues.remove(self.slots[id].level, id)
    }
    fn rotate(&mut self) {
        if let Some(id) = self.running.take() {
            self.ready(id)
        }
    }
    fn select(&mut self, event: Event) {
        self.choose(event, Selection::Default)
    }
    fn choose(&mut self, event: Event, mode: Selection) {
        if let Some(id) = self.running {
            if mode == Selection::Keep {
                return;
            }
            if mode == Selection::Default
                && (!R::preempt(event, P)
                    || (!matches!(event, Event::Wake(_) | Event::SelfPriority(_))
                        && !self
                            .queues
                            .top()
                            .is_some_and(|(l, _)| l > self.slots[id].level)))
            {
                return;
            }
            self.rotate()
        }
        if let Some((_, id)) = self.queues.top() {
            self.remove(id);
            self.running = Some(id);
            self.slots[id].state = State::Running;
            self.rules.on_next(id);
        }
    }
    pub fn level(&self, id: usize) -> Option<usize> {
        self.slots
            .get(id)
            .filter(|s| s.state != State::Vacant)
            .map(|s| s.level)
    }
    fn expire(&mut self) {
        if let Some(id) = self.running {
            let l = &mut self.slots[id].level;
            if R::demote(*l) {
                *l = l.saturating_sub(1)
            }
            self.slots[id].remaining = R::quantum(*l, self.slice).max(1);
            self.rotate()
        }
    }
    fn checked(&self, id: usize) -> Result<State, Error> {
        self.state(id).ok_or(Error::InvalidTask)
    }
    pub fn remaining(&self, id: usize) -> Option<u16> {
        self.level(id).map(|_| self.slots[id].remaining)
    }
    pub fn wake_many(&mut self, ids: &[usize]) -> Result<Option<usize>, Error> {
        self.batch(ids, true)
    }
    pub fn kill_many(&mut self, ids: &[usize]) -> Result<Option<usize>, Error> {
        self.batch(ids, false)
    }
    fn batch(&mut self, ids: &[usize], wake: bool) -> Result<Option<usize>, Error> {
        let Some(&last) = ids.last() else {
            return Ok(self.running);
        };
        for (n, &id) in ids.iter().enumerate() {
            let state = self.checked(id)?;
            if ids[..n].contains(&id)
                || !(state == State::Blocked || !wake && state == State::Ready)
            {
                return Err(Error::WrongState);
            }
        }
        for &id in ids {
            if wake {
                self.ready(id)
            } else {
                if self.slots[id].state == State::Ready {
                    self.remove(id)
                }
                self.slots[id].state = State::Vacant;
            }
        }
        self.select(if wake {
            Event::Wake(last)
        } else {
            Event::Kill(last)
        });
        Ok(self.running)
    }
    pub fn handle(&mut self, event: Event) -> Result<Option<usize>, Error> {
        self.transition(event, Selection::Default)
    }
    // Typed handlers pass a known variant. Fold the match before sharing code.
    #[inline(always)]
    fn transition(&mut self, event: Event, mode: Selection) -> Result<Option<usize>, Error> {
        use Error::*;
        use Event::*;
        match event {
            Create(id, l) => {
                if l >= L {
                    return Err(InvalidLevel);
                }
                if self.checked(id)? != State::Vacant {
                    return Err(WrongState);
                }
                self.slots[id].level = l;
                self.slots[id].remaining = R::quantum(l, self.slice).max(1);
                // RunHigherPriority compares the two tasks directly, even with FIFO.
                if mode == Selection::Higher {
                    if self.running.is_some_and(|cur| self.slots[cur].level >= l) {
                        self.ready(id);
                    } else {
                        self.rotate();
                        self.slots[id].state = State::Running;
                        self.running = Some(id);
                        self.rules.on_next(id);
                    }
                    return Ok(self.running);
                }
                self.ready(id)
            }
            Wake(id) => {
                if self.checked(id)? != State::Blocked {
                    return Err(WrongState);
                }
                self.ready(id)
            }
            Block | Terminate => {
                let id = self.running.take().ok_or(Idle)?;
                self.slots[id].state = if event == Block {
                    State::Blocked
                } else {
                    State::Vacant
                };
            }
            Kill(id) => {
                match self.checked(id)? {
                    State::Vacant => return Err(WrongState),
                    State::Ready => self.remove(id),
                    State::Running => return Err(WrongState),
                    State::Blocked => {}
                }
                self.slots[id].state = State::Vacant;
            }
            SelfPriority(l) => {
                let id = self.running.ok_or(Idle)?;
                if l >= L {
                    return Err(InvalidLevel);
                }
                self.slots[id].level = l;
                self.slots[id].remaining = R::quantum(l, self.slice).max(1);
            }
            Priority(id, l) => {
                if l >= L {
                    return Err(InvalidLevel);
                }
                let state = self.checked(id)?;
                if state == State::Vacant {
                    return Err(WrongState);
                }
                if state == State::Ready {
                    self.remove(id)
                }
                self.slots[id].level = l;
                self.slots[id].remaining = R::quantum(l, self.slice).max(1);
                if state == State::Ready {
                    self.ready(id)
                }
            }
            Tick => {
                if let Some(id) = self.running.filter(|&id| R::tick(self.slots[id].level)) {
                    self.slots[id].remaining = self.slots[id].remaining.saturating_sub(1);
                    if self.slots[id].remaining == 0 {
                        self.expire()
                    }
                }
            }
            Yield => self.rotate(),
            QuantumExpired => self.expire(),
        }
        self.choose(event, mode);
        Ok(self.running)
    }
}

/// Chain stateful delegates without changing the base scheduling rules.
pub struct Observe<R, F>(pub R, pub F);
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Change {
    Ready(usize),
    Next(usize),
}
impl<R: Rules, F: FnMut(Change)> Rules for Observe<R, F> {
    fn before(l: usize, a: usize, b: usize) -> bool {
        R::before(l, a, b)
    }
    fn quantum(l: usize, d: u16) -> u16 {
        R::quantum(l, d)
    }
    fn demote(l: usize) -> bool {
        R::demote(l)
    }
    fn tick(l: usize) -> bool {
        R::tick(l)
    }
    fn preempt(e: Event, d: bool) -> bool {
        R::preempt(e, d)
    }
    fn on_ready(&mut self, id: usize) {
        self.0.on_ready(id);
        (self.1)(Change::Ready(id))
    }
    fn on_next(&mut self, id: usize) {
        self.0.on_next(id);
        (self.1)(Change::Next(id))
    }
}
#[cfg(feature = "alloc")]
pub mod sparse {
    extern crate alloc;
    use super::Ready;
    use alloc::{
        boxed::Box,
        collections::{BTreeMap, VecDeque},
    };
    pub trait Policy {
        fn push(&mut self, id: usize);
        fn first(&self) -> Option<usize>;
        fn remove(&mut self, id: usize);
    }
    pub struct Ordered<F>(VecDeque<usize>, F);
    impl<F: Fn(usize, usize) -> bool> Ordered<F> {
        pub fn new(before: F) -> Self {
            Self(VecDeque::new(), before)
        }
    }
    impl<F: Fn(usize, usize) -> bool> Policy for Ordered<F> {
        fn push(&mut self, id: usize) {
            let i = self.0.partition_point(|&b| !(self.1)(id, b));
            self.0.insert(i, id)
        }
        fn first(&self) -> Option<usize> {
            self.0.front().copied()
        }
        fn remove(&mut self, id: usize) {
            let i = self.0.iter().position(|&v| v == id).unwrap();
            self.0.remove(i);
        }
    }
    /// Per-level policies replace Rules::before. Empty levels drop immediately.
    pub struct Sparse<F> {
        levels: BTreeMap<usize, Box<dyn Policy>>,
        make: F,
    }
    impl<F: FnMut(usize) -> Box<dyn Policy>> Sparse<F> {
        pub fn new(make: F) -> Self {
            Self {
                levels: BTreeMap::new(),
                make,
            }
        }
    }
    impl<const N: usize, const L: usize, F: FnMut(usize) -> Box<dyn Policy>> super::Fits<N, L>
        for Sparse<F>
    {
    }
    impl<F: FnMut(usize) -> Box<dyn Policy>> Ready for Sparse<F> {
        fn push(&mut self, l: usize, id: usize, _: fn(usize, usize, usize) -> bool) {
            self.levels
                .entry(l)
                .or_insert_with(|| (self.make)(l))
                .push(id)
        }
        fn top(&self) -> Option<(usize, usize)> {
            let (&l, q) = self.levels.last_key_value()?;
            Some((l, q.first()?))
        }
        fn remove(&mut self, l: usize, id: usize) {
            let q = self.levels.get_mut(&l).unwrap();
            q.remove(id);
            if q.first().is_none() {
                self.levels.remove(&l);
            }
        }
    }
}
