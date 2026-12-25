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
pub struct Context {
    caller: usize,
    peer_ready: bool,
    value: u32,
    result: u32,
}
impl Context {
    /// Eligible peer after the proposed operation, before the hook and commit.
    /// This view grants neither a wake permission nor access to a saved frame.
    pub fn peer(&self) -> Option<usize> {
        self.peer_ready.then_some(self.caller ^ 1)
    }
    pub fn caller(&self) -> usize {
        self.caller
    }
}
impl Call for Context {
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
    Park,
}
/// Caller bit i permits task i. IRQ bindings cover every task.
pub struct Binding(pub Request, pub u8, pub Action);
pub trait System: Sized {
    type Map: Mapper<Context, Next = usize>;
    type Hook: Injector<Self::Map, usize>;
    const TABLE: &'static [Binding];
    const RX: bool = false;
    const TIMER: bool = false;
    const WORKER: Option<fn(&mut dyn Services) -> !> = None;
    fn init() -> (Self::Map, Self::Hook);
    fn start(io: &mut impl Input) -> !;
}

pub const fn validate<S: System>() {
    let all = if S::WORKER.is_some() { 3 } else { 1 };
    let (mut tick, mut rx, mut i) = (false, false, 0);
    while i < S::TABLE.len() {
        let Binding(r, mask, op) = S::TABLE[i];
        assert!(mask != 0 && mask & !all == 0, "invalid caller mask");
        if matches!(op, Action::WakePeer | Action::Park) {
            assert!(all == 3, "missing peer")
        }
        match r {
            Request::Service(n) => {
                assert!(n >= 16, "reserved service");
                let mut j = 0;
                while j < i {
                    if let Request::Service(m) = S::TABLE[j].0 {
                        assert!(m != n, "duplicate service")
                    }
                    j += 1
                }
            }
            Request::Tick | Request::Receive => {
                assert!(
                    mask == all && matches!(op, Action::Local | Action::Choose),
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

pub struct Router<S: System> {
    map: S::Map,
    hook: S::Hook,
    ready: u8,
}
impl<S: System> Router<S> {
    pub fn boot() -> Self {
        const { validate::<S>() };
        let (map, hook) = S::init();
        Self {
            map,
            hook,
            ready: 1,
        }
    }
    /// Only the port supplies caller. A refusal never commits a frame or ready
    /// mask. Mapper-owned effects must be staged by the mapper if fallible.
    pub fn dispatch(&mut self, caller: usize, r: Request, value: u32) -> (usize, u32) {
        let refuse = (caller, DENIED);
        if caller >= 2 || self.ready & (1 << caller) == 0 {
            return refuse;
        }
        let Some(b) = S::TABLE
            .iter()
            .find(|b| b.0 == r && b.1 & (1 << caller) != 0)
        else {
            return refuse;
        };
        let peer = 1 << (caller ^ 1);
        let next_mask = match b.2 {
            Action::WakePeer if self.ready & peer == 0 => self.ready | peer,
            Action::Park if self.ready & peer != 0 => peer,
            Action::WakePeer | Action::Park => return refuse,
            _ => self.ready,
        };
        let mut view = Context {
            caller,
            peer_ready: next_mask & peer != 0,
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
            || id >= 2
            || next_mask & (1 << id) == 0
            || (b.2 == Action::Local && id != caller)
        {
            return refuse;
        }
        self.ready = next_mask;
        (id, view.result)
    }
}
