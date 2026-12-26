//! Single-core dispatch for permanent tasks. The port alone owns machine frames.
#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::task::dispatch_with;
pub use tinkertoy_rs::task::{Call, Injector, Mapper, Request};
pub use tt_startup::Event;
pub const DENIED: u32 = u32::MAX;

pub trait Services {
    fn invoke(&mut self, number: u8, value: u32) -> u32;
}
pub trait Input: Services {
    fn poll(&mut self) -> Option<Event>;
    fn send(&mut self, value: u8);
}
/// Exact storage for a task graph, without rounding overflow.
pub const fn bytes(count: usize) -> usize {
    count.div_ceil(8)
}
#[derive(Clone, Copy)]
struct Ready<const B: usize>([u8; B]);
impl<const B: usize> Ready<B> {
    // Callers check the task domain first. For B == 1 the offset is always
    // zero and no valid ID can shift by more than seven.
    #[inline(always)]
    const fn has(&self, id: usize) -> bool {
        if B == 1 {
            self.0[0] & (1 << id) != 0
        } else {
            self.0[id / 8] & (1 << (id % 8)) != 0
        }
    }
    fn toggle(&mut self, id: usize) {
        if B == 1 {
            self.0[0] ^= 1 << id
        } else {
            self.0[id / 8] ^= 1 << (id % 8)
        }
    }
}
pub struct Context<const B: usize = 1> {
    caller: usize,
    ready: Ready<B>,
    count: usize,
    value: u32,
    result: u32,
}
impl<const B: usize> Context<B> {
    /// Eligible peer after the proposed operation, before the hook and commit.
    /// This view grants neither a wake permission nor access to a saved frame.
    pub fn peer(&self) -> Option<usize> {
        (self.count == 2 && self.is_ready(self.caller ^ 1)).then_some(self.caller ^ 1)
    }
    pub fn is_ready(&self, id: usize) -> bool {
        id < self.count && self.ready.has(id)
    }
    pub fn caller(&self) -> usize {
        self.caller
    }
}
impl<const B: usize> Call for Context<B> {
    fn argument(&self, i: usize) -> Option<u32> {
        (i == 0).then_some(self.value)
    }
    fn reply(&mut self, value: u32) {
        self.result = value
    }
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Action {
    Local,
    Choose,
    WakePeer,
    Wake(u8),
    /// The service argument selects a dormant task in [first, end).
    WakeIn(usize, usize),
    Park,
}
#[derive(Clone, Copy)]
pub enum Callers {
    Mask(u8),
    All,
    Tasks(&'static [usize]),
}
const fn singleton<S: System>() -> bool {
    let mut i = 0;
    while i < S::TABLE.len() {
        if let Callers::Tasks(ids) = S::TABLE[i].callers {
            if ids.len() != 1 {
                return false;
            }
        }
        i += 1;
    }
    true
}
impl Callers {
    fn permits<S: System>(self, id: usize) -> bool {
        match self {
            Self::Mask(m) => id < 8 && m & (1 << id) != 0,
            Self::All => true,
            Self::Tasks(ids) => {
                if const { singleton::<S>() } {
                    ids[0] == id
                } else {
                    ids.binary_search(&id).is_ok()
                }
            }
        }
    }
    const fn check(self, n: usize, irq: bool, op: Action) {
        let (first, end) = match op {
            Action::Wake(id) => (id as usize, id as usize + 1),
            Action::WakeIn(lo, hi) => {
                assert!(lo < hi, "invalid wake target");
                (lo, hi)
            }
            _ => (0, 0),
        };
        assert!(end <= n, "invalid wake target");
        match self {
            Self::All => assert!(end == 0, "invalid wake target"),
            Self::Mask(m) => {
                assert!(m != 0 && (n >= 8 || m >> n == 0), "invalid caller mask");
                assert!(
                    !irq || (n <= 8 && m == u8::MAX >> (8 - n)),
                    "invalid interrupt route"
                );
                let mut i = first;
                while i < end && i < 8 {
                    assert!(m & (1 << i) == 0, "invalid wake target");
                    i += 1;
                }
            }
            Self::Tasks(ids) => {
                assert!(!ids.is_empty(), "invalid caller mask");
                assert!(!irq || ids.len() == n, "invalid interrupt route");
                let mut i = 0;
                while i < ids.len() {
                    assert!(
                        ids[i] < n && (i == 0 || ids[i - 1] < ids[i]),
                        "invalid caller list"
                    );
                    assert!(ids[i] < first || ids[i] >= end, "invalid wake target");
                    i += 1;
                }
            }
        }
    }
}
pub struct Binding {
    source: Request,
    callers: Callers,
    action: Action,
}
impl Binding {
    pub const fn new(source: Request, callers: Callers, action: Action) -> Self {
        Self {
            source,
            callers,
            action,
        }
    }
}
/// Preserve the compact low-eight caller syntax used by existing systems.
#[allow(non_snake_case)]
pub const fn Binding(source: Request, mask: u8, action: Action) -> Binding {
    Binding::new(source, Callers::Mask(mask), action)
}
/// Index zero runs System::start. Other entries are permanent service clients.
/// Priority is policy input, not an implicit scheduling decision.
#[derive(Clone, Copy)]
pub struct Task {
    pub entry: Option<fn(&mut dyn Services) -> !>,
    pub stack: usize,
    pub priority: u8,
    pub ready: bool,
}
pub trait System: Sized {
    /// Empty selects the original start + optional WORKER convention.
    const TASKS: &'static [Task] = &[];
    type Map;
    type Hook: Injector<Self::Map, usize>;
    const TABLE: &'static [Binding];
    const RX: bool = false;
    const TIMER: bool = false;
    const WORKER: Option<fn(&mut dyn Services) -> !> = None;
    fn init() -> (Self::Map, Self::Hook);
    fn start(io: &mut impl Input) -> !;
}

pub const fn count<S: System>() -> usize {
    if !S::TASKS.is_empty() {
        S::TASKS.len()
    } else if S::WORKER.is_some() {
        2
    } else {
        1
    }
}
const fn initial<S: System, const B: usize>() -> Ready<B> {
    assert!(bytes(count::<S>()) == B, "wrong ready capacity");
    let mut bits = Ready([0; B]);
    bits.0[0] = 1;
    let mut i = 0;
    while i < S::TASKS.len() {
        let task = S::TASKS[i];
        if i != 0 && task.ready {
            bits.0[i / 8] |= 1 << (i % 8);
        }
        i += 1;
    }
    bits
}
pub const fn validate<S: System>() {
    let n = count::<S>();

    assert!(
        S::TASKS.is_empty() || S::WORKER.is_none(),
        "mixed task declarations"
    );

    let mut i = 0;
    while i < S::TASKS.len() {
        let task = S::TASKS[i];
        assert!(task.entry.is_some() == (i != 0), "invalid task entry");
        assert!(i != 0 || task.ready, "main must start ready");
        assert!(
            task.stack >= 512 && task.stack <= 65536 && task.stack % 16 == 0,
            "invalid task stack"
        );
        i += 1;
    }
    let (mut tick, mut rx, mut i) = (false, false, 0);
    while i < S::TABLE.len() {
        let Binding {
            source: r,
            callers,
            action: op,
        } = S::TABLE[i];
        callers.check(n, matches!(r, Request::Tick | Request::Receive), op);
        match op {
            Action::WakePeer => assert!(n == 2, "missing peer"),
            Action::Park => assert!(n > 1, "missing peer"),
            _ => {}
        }
        match r {
            Request::Service(n) => {
                assert!(n >= 16, "reserved service");
                let mut j = 0;
                while j < i {
                    if let Request::Service(m) = S::TABLE[j].source {
                        assert!(m != n, "duplicate service")
                    }
                    j += 1
                }
            }
            Request::Tick | Request::Receive => {
                assert!(
                    matches!(op, Action::Local | Action::Choose),
                    "invalid interrupt route"
                );
                if matches!(r, Request::Tick) {
                    assert!(!tick, "duplicate timer");
                    tick = true
                } else {
                    assert!(!rx, "duplicate receive");
                    rx = true
                }
            }
            Request::Unknown => panic!("unknown source"),
        }
        i += 1
    }
    assert!(!tick || S::TIMER, "missing clock");
    assert!(tick == S::TIMER && rx == S::RX, "unbound interrupt");
}

// The table is private. Router::boot validates the original declarations first.
// A compact row carries no pointer, wide task ID or dynamic wake range.
#[derive(Clone, Copy)]
enum Small {
    Local,
    Choose,
    Park,
    Peer,
    Wake(u8),
}
type Row = (Request, u8, Small);
const fn compact<S: System, const L: usize>() -> Option<[Row; L]> {
    if L == 0 || L != S::TABLE.len() || count::<S>() > 8 {
        return None;
    }
    let mut rows = [(Request::Unknown, 0, Small::Local); L];
    let mut i = 0;
    while i < L {
        let b = &S::TABLE[i];
        let mask = match b.callers {
            Callers::Mask(m) => m,
            Callers::All => 255,
            Callers::Tasks(ids) => {
                let mut j = 0;
                let mut bits = 0;
                while j < ids.len() {
                    bits |= 1 << ids[j];
                    j += 1;
                }
                bits
            }
        };
        let op = match b.action {
            Action::Local => Small::Local,
            Action::Choose => Small::Choose,
            Action::Park => Small::Park,
            Action::WakePeer => Small::Peer,
            Action::Wake(id) => Small::Wake(id),
            Action::WakeIn(..) => return None,
        };
        rows[i] = (b.source, mask, op);
        i += 1;
    }
    Some(rows)
}

/// The machine entry supplies L = TABLE.len(). The default L = 0 keeps
/// direct callers on the generic lookup. Both use the same commit checks.
pub struct Router<S: System, const B: usize = 1, const L: usize = 0> {
    map: S::Map,
    hook: S::Hook,
    ready: Ready<B>,
}
impl<S: System, const B: usize, const L: usize> Router<S, B, L>
where
    S::Map: Mapper<Context<B>, Next = usize>,
{
    pub fn boot() -> Self {
        const { validate::<S>() };
        let (map, hook) = S::init();
        Self {
            map,
            hook,
            ready: const { initial::<S, B>() },
        }
    }
    #[inline(always)]
    fn action(caller: usize, r: Request) -> Option<Action> {
        if let Some(rows) = &const { compact::<S, L>() } {
            let row = rows.iter().find(|b| b.0 == r && b.1 & (1 << caller) != 0)?;
            return Some(match row.2 {
                Small::Local => Action::Local,
                Small::Choose => Action::Choose,
                Small::Park => Action::Park,
                Small::Peer => Action::WakePeer,
                Small::Wake(i) => Action::Wake(i),
            });
        }
        S::TABLE
            .iter()
            .find(|b| b.source == r && b.callers.permits::<S>(caller))
            .map(|b| b.action)
    }
    /// Only the port supplies caller. A refusal never commits a frame or ready
    /// mask. Mapper-owned effects must be staged by the mapper if fallible.
    pub fn dispatch(&mut self, caller: usize, r: Request, value: u32) -> (usize, u32) {
        let refuse = (caller, DENIED);
        if caller >= count::<S>() || !self.ready.has(caller) {
            return refuse;
        }
        let Some(action) = Self::action(caller, r) else {
            return refuse;
        };
        let mut next_mask = self.ready;
        match action {
            Action::Park => {
                next_mask.toggle(caller);
                if next_mask.0.iter().all(|&v| v == 0) {
                    return refuse;
                }
            }
            Action::Choose | Action::Local => {}
            wake => {
                let id = match wake {
                    Action::WakePeer => caller ^ 1,
                    Action::Wake(i) => i as usize,
                    Action::WakeIn(lo, hi) if (lo..hi).contains(&(value as usize)) => {
                        value as usize
                    }
                    _ => return refuse,
                };
                if self.ready.has(id) {
                    return refuse;
                }
                next_mask.toggle(id)
            }
        }
        let mut view = Context {
            caller,
            ready: next_mask,
            count: count::<S>(),
            value,
            result: 0,
        };
        let hook = &mut self.hook;
        let id = dispatch_with(
            &mut self.map,
            &mut view,
            r,
            caller,
            |m: &mut S::Map, p, n: &mut usize| hook.inject(m, p, n),
        );
        if view.result == DENIED
            || id >= count::<S>()
            || !next_mask.has(id)
            || (matches!(action, Action::Local) && id != caller)
        {
            return refuse;
        }
        self.ready = next_mask;
        (id, view.result)
    }
}
