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
/// Unit storage is available only to a single-priority scheduler.
pub trait Rank<const L: usize>: Copy {
    fn store(level: usize) -> Self;
    fn read(self) -> usize;
}
impl<const L: usize> Rank<L> for usize {
    fn store(level: usize) -> Self {
        level
    }
    fn read(self) -> usize {
        self
    }
}
impl Rank<1> for () {
    fn store(_: usize) {}
    fn read(self) -> usize {
        0
    }
}
pub trait Budget: Copy {
    fn store(value: u16) -> Self;
    fn read(self) -> Option<u16>;
}
impl Budget for u16 {
    fn store(value: u16) -> Self {
        value
    }
    fn read(self) -> Option<u16> {
        Some(self)
    }
}
impl Budget for () {
    fn store(_: u16) {}
    fn read(self) -> Option<u16> {
        None
    }
}
#[derive(Clone, Copy, Default)]
struct Queue {
    head: Option<usize>,
    tail: Option<usize>,
}
#[path = "scheduler/assembly.rs"]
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
impl<const N: usize, const L: usize> Default for Linked<N, L> {
    fn default() -> Self {
        Self {
            queues: [Queue::default(); L],
            links: [None; N],
        }
    }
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
/// Proof that no transition has occurred since the scheduler was constructed.
/// No public conversion from an arbitrary scheduler or mutable access.
pub struct Fresh<S>(S);
impl<S> Fresh<S> {
    pub fn profile<H>(self) -> Fresh<assembly::Assembler<S, H>> {
        Fresh(assembly::Assembler::new(self.0))
    }
    pub(crate) fn consume(self) -> S {
        self.0
    }
}
pub struct Multi<
    const N: usize,
    const LEVELS: usize,
    const PREEMPT: bool,
    R = RoundRobin,
    Q = Linked<N, LEVELS>,
    D = usize,
    B = u16,
> {
    pub rules: R,
    states: [State; N],
    levels: [D; N],
    budgets: [B; N],
    queues: Q,
    running: Option<usize>,
    slice: B,
}
impl<const N: usize, const L: usize, const P: bool> Multi<N, L, P> {
    pub fn new(slice: u16) -> Self {
        Self::with_rules(slice, RoundRobin)
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules> Multi<N, L, P, R> {
    pub fn with_rules(slice: u16, rules: R) -> Self {
        Self::assemble(slice, rules, Linked::default())
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules, Q: Fits<N, L>> Multi<N, L, P, R, Q> {
    pub fn assemble(slice: u16, rules: R, queues: Q) -> Self {
        Self::with_storage(slice, rules, queues)
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules, Q: Ready, D: Rank<L>, B: Budget>
    Multi<N, L, P, R, Q, D, B>
{
    pub fn fresh(slice: B, rules: R, queues: Q) -> Fresh<Self>
    where
        Q: Fits<N, L>,
    {
        Fresh(Self::with_storage(slice, rules, queues))
    }
    pub fn with_storage(slice: B, rules: R, queues: Q) -> Self
    where
        Q: Fits<N, L>,
    {
        assert!(queues.top().is_none());
        const {
            assert!(L > 0);
        }
        assert!(slice.read() != Some(0));
        Self {
            rules,
            states: [State::Vacant; N],
            levels: [D::store(0); N],
            budgets: [B::store(0); N],
            queues,
            running: None,
            slice,
        }
    }
    pub fn state(&self, id: usize) -> Option<State> {
        self.states.get(id).copied()
    }
    pub fn current(&self) -> Option<usize> {
        self.running
    }
    fn ready(&mut self, id: usize) {
        self.rules.on_ready(id);
        let level = self.levels[id].read();
        self.queues.push(level, id, R::before);
        self.states[id] = State::Ready;
    }
    fn remove(&mut self, id: usize) {
        self.queues.remove(self.levels[id].read(), id)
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
                            .is_some_and(|(l, _)| l > self.levels[id].read())))
            {
                return;
            }
            self.rotate()
        }
        if let Some((_, id)) = self.queues.top() {
            self.remove(id);
            self.running = Some(id);
            self.states[id] = State::Running;
            self.rules.on_next(id);
        }
    }
    pub fn level(&self, id: usize) -> Option<usize> {
        self.state(id)
            .filter(|s| *s != State::Vacant)
            .map(|_| self.levels[id].read())
    }
    fn assign(&mut self, id: usize, l: usize) {
        self.levels[id] = D::store(l);
        if let Some(slice) = self.slice.read() {
            self.budgets[id] = B::store(R::quantum(l, slice).max(1))
        }
    }
    fn expire(&mut self) {
        if let Some(id) = self.running {
            let l = self.levels[id].read();
            self.assign(id, if R::demote(l) { l.saturating_sub(1) } else { l });
            self.rotate()
        }
    }
    fn checked(&self, id: usize) -> Result<State, Error> {
        self.state(id).ok_or(Error::InvalidTask)
    }
    pub fn remaining(&self, id: usize) -> Option<u16> {
        self.level(id).and_then(|_| self.budgets[id].read())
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
                if self.states[id] == State::Ready {
                    self.remove(id)
                }
                self.states[id] = State::Vacant;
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
                self.assign(id, l);
                // RunHigherPriority compares the two tasks directly, even with FIFO.
                if mode == Selection::Higher {
                    if self.running.is_some_and(|cur| self.levels[cur].read() >= l) {
                        self.ready(id);
                    } else {
                        self.rotate();
                        self.states[id] = State::Running;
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
                self.states[id] = if event == Block {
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
                self.states[id] = State::Vacant;
            }
            SelfPriority(l) => {
                let id = self.running.ok_or(Idle)?;
                if l >= L {
                    return Err(InvalidLevel);
                }
                self.assign(id, l);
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
                self.assign(id, l);
                if state == State::Ready {
                    self.ready(id)
                }
            }
            Tick => {
                if let Some(id) = self.running.filter(|&id| R::tick(self.levels[id].read())) {
                    let Some(n) = self.budgets[id].read() else {
                        return Ok(self.running);
                    };
                    self.budgets[id] = B::store(n.saturating_sub(1));
                    if n <= 1 {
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
    /// Retained levels match the original map lifetime. The default drops empty levels.
    pub struct Sparse<F> {
        levels: BTreeMap<usize, Box<dyn Policy>>,
        make: F,
        retain: bool,
    }
    impl<F: FnMut(usize) -> Box<dyn Policy>> Sparse<F> {
        /// Move pending IDs in the old dequeue order. A non-empty replacement
        /// or missing level is rejected before either queue is changed.
        fn replace(
            &mut self,
            level: usize,
            mut replacement: Box<dyn Policy>,
        ) -> Result<Box<dyn Policy>, Box<dyn Policy>> {
            let Some(old) = self.levels.get_mut(&level) else {
                return Err(replacement);
            };
            if replacement.first().is_some() {
                return Err(replacement);
            }
            while let Some(id) = old.first() {
                old.remove(id);
                replacement.push(id)
            }
            Ok(core::mem::replace(old, replacement))
        }
        pub fn retained(make: F) -> Self {
            Self {
                retain: true,
                ..Self::new(make)
            }
        }
        pub fn new(make: F) -> Self {
            Self {
                levels: BTreeMap::new(),
                make,
                retain: false,
            }
        }
    }
    impl<
            const N: usize,
            const L: usize,
            const P: bool,
            R,
            F: FnMut(usize) -> Box<dyn Policy>,
            D,
            B,
        > super::Multi<N, L, P, R, Sparse<F>, D, B>
    {
        /// Changes only the selected ready level. The running task stays put.
        pub fn replace_policy(
            &mut self,
            level: usize,
            policy: Box<dyn Policy>,
        ) -> Result<Box<dyn Policy>, Box<dyn Policy>> {
            self.queues.replace(level, policy)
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
            let (&l, q) = self
                .levels
                .iter()
                .rev()
                .find(|(_, q)| q.first().is_some())?;
            Some((l, q.first()?))
        }
        fn remove(&mut self, l: usize, id: usize) {
            let q = self.levels.get_mut(&l).unwrap();
            q.remove(id);
            if !self.retain && q.first().is_none() {
                self.levels.remove(&l);
                // BTreeMap keeps an empty root until drop. Return it to the
                // board heap when the last non-retained level disappears.
                if self.levels.is_empty() {
                    self.levels = BTreeMap::new()
                }
            }
        }
    }
}
