//! Typed analogue of Scheduler::Assembler. A missing binding removes the
//! corresponding operation from the interface. No runtime handler table.
use super::*;
use core::marker::PhantomData;
pub type Outcome = Result<Option<usize>, Error>;
pub trait Signal {
    fn event(self) -> Event;
}
macro_rules! signals {
    ($($name:ident $(($($field:ident),+))?),+ $(,)?) => {$(
        #[derive(Clone,Copy)]
        pub struct $name $(($(pub signals!(@ty $field)),+))?;
        impl Signal for $name {
            fn event(self)->Event {
                let Self $(($($field),+))?=self;
                Event::$name $(($($field),+))?
            }
        }
    )+};
    (@ty $name:ident)=>{usize}
}
signals!(
    Create(id, level),
    Wake(id),
    Block,
    Terminate,
    Yield,
    Kill(id),
    Priority(id, level),
    SelfPriority(level),
    Tick,
    QuantumExpired
);

pub trait Route<E> {
    type Handler;
}
/// Declare only the events that this application needs.
#[macro_export]
macro_rules! schedule_profile {
    ($vis:vis $name:ident { $($event:ty => $handler:ty),* $(,)? })=>{
        $vis struct $name;
        $(impl $crate::scheduler::assembly::Route<$event> for $name{type Handler=$handler;})*
    }
}
pub trait Handle<E> {
    fn send(&mut self, event: E) -> Outcome;
}
/// Custom handlers must preserve the signal's state transition and leave
/// the scheduler unchanged on rejection. Controller relies on this for rollback.
pub trait Handler<S, E> {
    fn run(s: &mut S, event: E) -> Outcome;
}
pub struct Assembler<S, H> {
    inner: S,
    profile: PhantomData<H>,
}
impl<S, H> Assembler<S, H> {
    pub fn new(inner: S) -> Self {
        Self {
            inner,
            profile: PhantomData,
        }
    }
    pub fn scheduler(&self) -> &S {
        &self.inner
    }
}
impl<S, H: Route<E>, E> Handle<E> for Assembler<S, H>
where
    H::Handler: Handler<S, E>,
{
    fn send(&mut self, event: E) -> Outcome {
        H::Handler::run(&mut self.inner, event)
    }
}
/// The dimensions are part of the controller/scheduler contract.
pub trait Schedule<const N: usize, const L: usize, const P: bool> {
    fn current(&self) -> Option<usize>;
    fn state(&self, id: usize) -> Option<State>;
    fn level(&self, id: usize) -> Option<usize>;
    fn remaining(&self, id: usize) -> Option<u16>;
}
impl<const N: usize, const L: usize, const P: bool, R: Rules, Q: Ready, D: Rank<L>, B: Budget>
    Schedule<N, L, P> for Multi<N, L, P, R, Q, D, B>
{
    fn current(&self) -> Option<usize> {
        self.current()
    }
    fn state(&self, id: usize) -> Option<State> {
        self.state(id)
    }
    fn level(&self, id: usize) -> Option<usize> {
        self.level(id)
    }
    fn remaining(&self, id: usize) -> Option<u16> {
        self.remaining(id)
    }
}
impl<const N: usize, const L: usize, const P: bool, S: Schedule<N, L, P>, H> Schedule<N, L, P>
    for Assembler<S, H>
{
    fn current(&self) -> Option<usize> {
        self.inner.current()
    }
    fn state(&self, id: usize) -> Option<State> {
        self.inner.state(id)
    }
    fn level(&self, id: usize) -> Option<usize> {
        self.inner.level(id)
    }
    fn remaining(&self, id: usize) -> Option<u16> {
        self.inner.remaining(id)
    }
}
impl<
        const N: usize,
        const L: usize,
        const P: bool,
        R: Rules,
        Q: Ready,
        D: Rank<L>,
        B: Budget,
        E: Signal,
    > Handle<E> for Multi<N, L, P, R, Q, D, B>
{
    fn send(&mut self, e: E) -> Outcome {
        self.transition(e.event(), Selection::Default)
    }
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Selection {
    Default,
    Keep,
    Higher,
    Balance,
}
pub struct Standard;
impl<S: Handle<E>, E> Handler<S, E> for Standard {
    fn run(s: &mut S, e: E) -> Outcome {
        s.send(e)
    }
}
pub struct Keep;
pub struct Higher;
pub struct Balance;
pub struct Rotate;
pub struct Ignore;
macro_rules! strategy {
    ($kind:ty,$signal:ty,$mode:ident) => {
        impl<
                const N: usize,
                const L: usize,
                const P: bool,
                R: Rules,
                Q: Ready,
                D: Rank<L>,
                B: Budget,
            > Handler<Multi<N, L, P, R, Q, D, B>, $signal> for $kind
        {
            fn run(s: &mut Multi<N, L, P, R, Q, D, B>, e: $signal) -> Outcome {
                s.transition(e.event(), Selection::$mode)
            }
        }
    };
}
strategy!(Keep, Create, Keep);
strategy!(Higher, Create, Higher);
strategy!(Keep, Wake, Keep);
strategy!(Balance, Wake, Balance);
strategy!(Balance, SelfPriority, Balance);
strategy!(Keep, Kill, Keep);
strategy!(Keep, Priority, Keep);
impl<S: Handle<Yield>> Handler<S, Tick> for Rotate {
    fn run(s: &mut S, _: Tick) -> Outcome {
        s.send(Yield)
    }
}
impl<const N: usize, const L: usize, const P: bool, R: Rules, Q: Ready, D: Rank<L>, B: Budget>
    Handler<Multi<N, L, P, R, Q, D, B>, Tick> for Ignore
{
    fn run(s: &mut Multi<N, L, P, R, Q, D, B>, _: Tick) -> Outcome {
        Ok(s.current())
    }
}
/// A single FIFO ignores priority for placement, but the scheduler still
/// retains task priority for pairwise admission decisions.
#[derive(Clone, Copy)]
pub struct Fifo<const N: usize>(Linked<N, 1>);
impl<const N: usize> Default for Fifo<N> {
    fn default() -> Self {
        // Materialize the empty links at compile time, including for large N.
        const {
            Self(Linked {
                queues: [Queue {
                    head: None,
                    tail: None,
                }],
                links: [None; N],
            })
        }
    }
}
impl<const N: usize, const L: usize> Fits<N, L> for Fifo<N> {}
impl<const N: usize> Ready for Fifo<N> {
    fn push(&mut self, _: usize, id: usize, _: fn(usize, usize, usize) -> bool) {
        self.0.push(0, id, |_, _, _| false)
    }
    fn top(&self) -> Option<(usize, usize)> {
        self.0.top()
    }
    fn remove(&mut self, _: usize, id: usize) {
        self.0.remove(0, id)
    }
}

/// Bind the creation signal to the read-only task capability. A fixed-level
/// FIFO can send Create(slot, 0) without requiring any priority field.
pub fn create_ranked(
    scheduler: &mut impl Handle<Create>,
    slot: usize,
    task: &impl crate::task::Priority,
) -> Outcome {
    scheduler.send(Create(slot, usize::from(task.priority())))
}
