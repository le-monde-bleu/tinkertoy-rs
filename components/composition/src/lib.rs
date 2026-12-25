//! Open composition of serialized jobs and logical task lifecycles.
//! Hardware frames remain entirely in the startup port.
#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant},
    scheduler::{
        assembly::{Higher, Keep},
        Multi,
    },
};
pub use tinkertoy_rs::{
    controller::{Failure, Properties},
    events::Registry,
    memory::{Book, FreeList},
    modules::{Bindings, Inbox, Job, Pool, Rejected, Sampler, Slots, Tasks},
    request::{Queue, Ring, Shift},
    runtime::Id,
    schedule_profile,
    scheduler::{
        assembly::{
            Assembler, Block, Create, Fifo, Handler, Outcome, Route, Standard, Terminate, Tick,
            Wake, Yield,
        },
        Error, Event, Fits, Linked, Ready, RoundRobin, Rules, State,
    },
    transfer::{Notice, OneShot},
};

/// Like the original Pipeline, keep the buffer borrow inside the channel.
/// The caller selects all four providers and owns the dispatch loop.
pub fn pipeline<R: Bindings, Q: Queue<Job>, B: Pool, T: Tasks>(
    bytes: &mut [u8; 1],
) -> (
    Inbox<R, Q, B>,
    Sampler<'_, OneShot, Ring<()>, { u32::MAX }, T>,
) {
    (Inbox::default(), Sampler::new(bytes))
}

/// Backends choose order, never membership or priority. A broken backend
/// stops execution before an invalid candidate can reach Multi::choose.
struct Checked<Q, const N: usize> {
    store: Q,
    levels: [Option<u8>; N],
}
impl<Q: Fits<N, L>, const N: usize, const L: usize> Fits<N, L> for Checked<Q, N> {}
impl<Q: Ready, const N: usize> Ready for Checked<Q, N> {
    fn push(&mut self, l: usize, id: usize, order: fn(usize, usize, usize) -> bool) {
        require(self.levels[id].is_none());
        self.store.push(l, id, order);
        self.levels[id] = Some(l as u8);
    }
    fn remove(&mut self, l: usize, id: usize) {
        require(self.levels[id] == Some(l as u8));
        self.store.remove(l, id);
        self.levels[id] = None;
    }
    fn top(&self) -> Option<(usize, usize)> {
        match self.store.top() {
            None => {
                require(self.levels.iter().all(Option::is_none));
                None
            }
            Some((_, id)) => Some((
                self.levels
                    .get(id)
                    .copied()
                    .flatten()
                    .unwrap_or_else(|| invalid()) as usize,
                id,
            )),
        }
    }
}

/// A disposable snapshot for the local Create handler. Return None to keep
/// the incumbent, or nominate only the newly created higher-priority task.
pub struct View {
    pub running: Option<(usize, usize)>,
}
struct Admit<H>(core::marker::PhantomData<H>);
impl<
        const N: usize,
        const L: usize,
        const P: bool,
        R: Rules,
        Q: Ready,
        H: Handler<View, Create>,
    > Handler<Multi<N, L, P, R, Q>, Create> for Admit<H>
{
    fn run(s: &mut Multi<N, L, P, R, Q>, e: Create) -> Outcome {
        let running = s.current().map(|id| (id, s.level(id).unwrap()));
        match H::run(&mut View { running }, e)? {
            None => Keep::run(s, e),
            Some(id) if id == e.0 && running.is_none_or(|(_, p)| e.1 > p) => Higher::run(s, e),
            _ => Err(Error::InvalidTask),
        }
    }
}
// A local route never receives &mut Multi. Other events opt in separately.
struct Routes<H>(core::marker::PhantomData<H>);
impl<H: Route<Create>> Route<Create> for Routes<H> {
    type Handler = Admit<H::Handler>;
}
macro_rules! forward {
 ($($e:ty),*)=>{$(impl<H:Route<$e,Handler=Standard>> Route<$e> for Routes<H>{type Handler=Standard;})*}
}
forward!(Wake, Block, Terminate, Yield, Tick);
type Machine<Q, R, H, const N: usize, const L: usize, const P: bool> =
    Assembler<Multi<N, L, P, R, Checked<Q, N>>, Routes<H>>;

/// No public raw controller, mutable task table, stack offsets or saved frames.
/// The book accounts for logical stack reservations only.
pub struct Lifecycle<Q, R, H, A, B, const N: usize, const L: usize, const P: bool>(
    Controller<B, Constant<8>, N, L, P, Machine<Q, R, H, N, L, P>, A>,
);
impl<
        Q: Fits<N, L>,
        R: Rules,
        H,
        A: Properties,
        B: Book,
        const N: usize,
        const L: usize,
        const P: bool,
    > Lifecycle<Q, R, H, A, B, N, L, P>
{
    #[inline(always)]
    pub fn new(queue: Q, rules: R, book: B, slice: u16) -> Self {
        let q = Checked {
            store: queue,
            levels: [None; N],
        };
        Self(Controller::from_fresh(
            Allocator::new(book),
            Multi::fresh(slice, rules, q).profile(),
        ))
    }
    pub fn current(&self) -> Option<usize> {
        self.0.current()
    }
    pub fn state(&self, id: usize) -> Option<State> {
        self.0.state(id)
    }
    pub fn create(
        &mut self,
        size: usize,
        level: u8,
        init: impl FnOnce(&mut A) -> bool,
    ) -> Result<usize, Failure>
    where
        H: Route<Create>,
        H::Handler: Handler<View, Create>,
    {
        self.0
            .create_initialized(size, level, |b, a| init(a).then_some(b.offset()))
    }
    pub fn exit(&mut self, finish: impl FnOnce(A)) -> Result<(), Failure>
    where
        H: Route<Terminate, Handler = Standard>,
    {
        self.0.terminate_with(finish)
    }
    pub fn block(&mut self) -> Result<(), Failure>
    where
        H: Route<Block, Handler = Standard>,
    {
        self.0.block()
    }
    pub fn wake(&mut self, id: usize) -> Result<(), Failure>
    where
        H: Route<Wake, Handler = Standard>,
    {
        self.0.wake(id)
    }
    pub fn tick(&mut self)
    where
        H: Route<Tick, Handler = Standard>,
    {
        self.0.tick()
    }
    pub fn yield_now(&mut self)
    where
        H: Route<Yield, Handler = Standard>,
    {
        self.0.yield_now()
    }
}

// Share the cold failure path across queue operations and storage types.
#[cold]
#[inline(never)]
fn invalid() -> ! {
    panic!("not ready")
}
#[inline(always)]
fn require(ok: bool) {
    if !ok {
        invalid()
    }
}
