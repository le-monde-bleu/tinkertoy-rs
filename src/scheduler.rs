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
    next: Option<usize>,
}
#[derive(Clone, Copy, Default)]
struct Queue {
    head: Option<usize>,
    tail: Option<usize>,
}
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
pub struct Multi<const N: usize, const LEVELS: usize, const PREEMPT: bool, R = RoundRobin> {
    pub rules: R,
    slots: [Slot; N],
    queues: [Queue; LEVELS],
    running: Option<usize>,
    slice: u16,
    remaining: u16,
}
impl<const N: usize, const L: usize, const P: bool> Multi<N, L, P> {
    pub fn new(slice: u16) -> Self {
        Self::with_rules(slice, RoundRobin)
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules> Multi<N, L, P, R> {
    pub fn with_rules(slice: u16, rules: R) -> Self {
        assert!(L > 0 && slice > 0);
        Self {
            rules,
            slots: [Slot {
                state: State::Vacant,
                level: 0,
                next: None,
            }; N],
            queues: [Queue::default(); L],
            running: None,
            slice,
            remaining: slice,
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
        let q = &mut self.queues[level];
        let (mut prev, mut next) = (None, q.head);
        while let Some(i) = next {
            if R::before(level, id, i) {
                break;
            }
            prev = next;
            next = self.slots[i].next;
        }
        self.slots[id].next = next;
        if let Some(i) = prev {
            self.slots[i].next = Some(id)
        } else {
            q.head = Some(id)
        }
        if next.is_none() {
            q.tail = Some(id)
        }
        self.slots[id].state = State::Ready;
    }
    fn remove(&mut self, id: usize) {
        let slot = self.slots[id];
        let q = &mut self.queues[slot.level];
        let mut prev = None;
        let mut ptr = q.head;
        while let Some(i) = ptr {
            if i == id {
                break;
            }
            prev = ptr;
            ptr = self.slots[i].next;
        }
        if let Some(i) = prev {
            self.slots[i].next = slot.next
        } else {
            q.head = slot.next
        }
        if q.tail == Some(id) {
            q.tail = prev
        }
        self.slots[id].next = None;
    }
    fn rotate(&mut self) {
        if let Some(id) = self.running.take() {
            self.ready(id)
        }
    }
    fn select(&mut self, event: Event) {
        if let Some(id) = self.running {
            if !R::preempt(event, P)
                || !self.queues[self.slots[id].level + 1..]
                    .iter()
                    .any(|q| q.head.is_some())
            {
                return;
            }
            self.rotate()
        }
        if let Some(id) = self.queues.iter().rev().find_map(|q| q.head) {
            self.remove(id);
            self.running = Some(id);
            self.slots[id].state = State::Running;
            self.rules.on_next(id);
            self.remaining = R::quantum(self.slots[id].level, self.slice).max(1);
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
            self.rotate()
        }
    }
    fn checked(&self, id: usize) -> Result<State, Error> {
        self.state(id).ok_or(Error::InvalidTask)
    }
    pub fn handle(&mut self, event: Event) -> Result<Option<usize>, Error> {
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
                    State::Running => self.running = None,
                    State::Blocked => {}
                }
                self.slots[id].state = State::Vacant;
            }
            SelfPriority(l) => return self.handle(Priority(self.running.ok_or(Idle)?, l)),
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
                if state == State::Ready {
                    self.ready(id)
                }
            }
            Tick => {
                if self.running.is_some_and(|id| R::tick(self.slots[id].level)) {
                    self.remaining -= 1;
                    if self.remaining == 0 {
                        self.expire()
                    }
                }
            }
            Yield => self.rotate(),
            QuantumExpired => self.expire(),
        }
        self.select(event);
        Ok(self.running)
    }
}
