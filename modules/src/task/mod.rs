//! Logical task records. No saved frame, machine address, scheduler or allocator.
use crate::syscall::Call;

mod controller;
mod with;
pub use controller::{Controller, CreateError, Error, Lifecycle, Retirable};
pub use with::With;

pub struct Shared {
    pub handler: usize,
}
pub struct Dedicated {
    pub slot: usize,
}
pub struct Recyclable<B> {
    pub slot: usize,
    pub allocation: B,
}

/// Reserve a logical interval only. Dropping a rejected record rolls it back.
pub fn reserve<A: crate::memory::Allocate>(
    allocator: &A,
    slot: usize,
    bytes: usize,
) -> Option<Recyclable<A::Block<'_>>> {
    Some(Recyclable {
        slot,
        allocation: allocator.allocate(bytes)?,
    })
}

/// Optional I/O can declare which stack forms it supports.
pub trait Compatible<S> {}
impl<S> Compatible<S> for () {}

/// A single unread scalar result. Shared event handlers have no suspended caller.
#[derive(Default)]
pub struct Reply(Option<u32>);
impl Compatible<Dedicated> for Reply {}
impl<B> Compatible<Recyclable<B>> for Reply {}

pub struct Task<S, Properties = (), IO = ()> {
    io: IO,
    properties: Properties,
    stack: S,
}

impl<S, P, I: Compatible<S>> Task<S, P, I> {
    pub const fn new(stack: S, properties: P, io: I) -> Self {
        Self {
            stack,
            properties,
            io,
        }
    }
}

impl<S, P, I> Task<S, P, I> {
    pub fn stack(&self) -> &S {
        &self.stack
    }
    pub fn properties(&self) -> &P {
        &self.properties
    }
    pub fn io(&self) -> &I {
        &self.io
    }
}

impl<S, P> Task<S, P, Reply> {
    pub fn call<const ID: u8>(&mut self, port: &mut impl Call<ID>, arg: u32) -> Result<(), Error> {
        if self.io.0.is_some() {
            return Err(Error::Busy);
        }
        self.io.0 = Some(port.call(arg));
        Ok(())
    }
    pub fn take_reply(&mut self) -> Option<u32> {
        self.io.0.take()
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    Vacant,
    Ready,
    Running,
    Blocked,
}

pub trait Priority {
    fn priority(&self) -> u8;
}
pub trait Identifier {
    fn id(&self) -> usize;
}
pub trait MutableLevel: Priority {
    /// A rejected change must leave the record unchanged.
    fn set_level(&mut self, p: u8) -> bool;
}
/// A permanent task may need priority without an ID, state or time slice.
pub struct Level(pub u8);
impl Priority for Level {
    fn priority(&self) -> u8 {
        self.0
    }
}
impl MutableLevel for Level {
    fn set_level(&mut self, p: u8) -> bool {
        self.0 = p;
        true
    }
}
pub trait Status {
    fn state(&self) -> State;
    fn set_state(&mut self, s: State);
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(transparent)]
pub struct Packed(u8);
impl Packed {
    pub fn new(id: usize, level: u8, state: State) -> Option<Self> {
        if id >= 16 || level >= 4 {
            return None;
        }
        let mut v = Self(id as u8 | level << 4);
        v.set_state(state);
        Some(v)
    }
}
impl Identifier for Packed {
    fn id(&self) -> usize {
        usize::from(self.0 & 15)
    }
}
impl Priority for Packed {
    fn priority(&self) -> u8 {
        (self.0 >> 4) & 3
    }
}
impl MutableLevel for Packed {
    fn set_level(&mut self, p: u8) -> bool {
        if p > 3 {
            return false;
        }
        self.0 = (self.0 & 0xcf) | (p << 4);
        true
    }
}
impl Status for Packed {
    fn state(&self) -> State {
        [State::Vacant, State::Ready, State::Running, State::Blocked][(self.0 >> 6) as usize]
    }
    fn set_state(&mut self, s: State) {
        let code = match s {
            State::Vacant => 0,
            State::Ready => 1,
            State::Running => 2,
            State::Blocked => 3,
        };
        self.0 = (self.0 & 63) | (code << 6)
    }
}

/// Independent fields. Use () for an omitted ID or quantum.
pub struct Attributes<I = usize, Q = ()> {
    pub id: I,
    pub priority: u8,
    pub state: State,
    pub quantum: Q,
}
impl<Q> Identifier for Attributes<usize, Q> {
    fn id(&self) -> usize {
        self.id
    }
}
impl<I, Q> Priority for Attributes<I, Q> {
    fn priority(&self) -> u8 {
        self.priority
    }
}
impl<I, Q> MutableLevel for Attributes<I, Q> {
    fn set_level(&mut self, p: u8) -> bool {
        self.priority = p;
        true
    }
}
impl<I, Q> Status for Attributes<I, Q> {
    fn state(&self) -> State {
        self.state
    }
    fn set_state(&mut self, s: State) {
        self.state = s
    }
}
impl<S, P: Identifier, I> Identifier for Task<S, P, I> {
    fn id(&self) -> usize {
        self.properties.id()
    }
}
impl<S, P: Priority, I> Priority for Task<S, P, I> {
    fn priority(&self) -> u8 {
        self.properties.priority()
    }
}
impl<S, P: MutableLevel, I> MutableLevel for Task<S, P, I> {
    fn set_level(&mut self, p: u8) -> bool {
        self.properties.set_level(p)
    }
}
impl<S, P: Status, I> Status for Task<S, P, I> {
    fn state(&self) -> State {
        self.properties.state()
    }
    fn set_state(&mut self, s: State) {
        self.properties.set_state(s)
    }
}

/// A fallible step takes ownership, so any partial result is dropped on error.
pub trait Init<T, E> {
    fn init(self, value: T) -> Result<T, E>;
}
impl<T, E, F: FnOnce(T) -> Result<T, E>> Init<T, E> for F {
    fn init(self, value: T) -> Result<T, E> {
        self(value)
    }
}
pub struct Chain<A, B>(pub A, pub B);
impl<T, E, A: Init<T, E>, B: Init<T, E>> Init<T, E> for Chain<A, B> {
    fn init(self, value: T) -> Result<T, E> {
        self.1.init(self.0.init(value)?)
    }
}
pub trait Finalize<T> {
    fn finish(self, task: T);
}
impl<T, F: FnOnce(T)> Finalize<T> for F {
    fn finish(self, task: T) {
        self(task)
    }
}
impl<B, P, I> Task<Recyclable<B>, P, I> {
    pub fn retire(
        self,
        io: impl Finalize<I>,
        props: impl Finalize<P>,
        stack: impl Finalize<Recyclable<B>>,
    ) {
        io.finish(self.io);
        props.finish(self.properties);
        stack.finish(self.stack)
    }
}
pub struct SetLevel(pub u8);
impl<T: MutableLevel> Init<T, u8> for SetLevel {
    fn init(self, mut t: T) -> Result<T, u8> {
        if t.set_level(self.0) {
            Ok(t)
        } else {
            Err(self.0)
        }
    }
}
pub struct SetState(pub State);
impl<T: Status> Init<T, u8> for SetState {
    fn init(self, mut t: T) -> Result<T, u8> {
        t.set_state(self.0);
        Ok(t)
    }
}
