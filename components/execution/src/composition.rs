//! Default event composition. The three service IDs plus idle require four slots.
use crate::runtime::Events;
pub use tt_interfaces::{modules::*, Id};
use tt_scheduler::kernel::{OnCreate, Policy};

impl<P: Policy<Id>, H: OnCreate<Id, P>, const D: usize, const W: usize> Scheduler<4>
    for Events<P, H, 3, D, W>
{
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        self.post(id, sp)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        self.complete()
    }
    fn busy(&self, id: Id) -> bool {
        self.busy(id)
    }
}

pub struct Managed<S, R> {
    scheduler: S,
    handlers: R,
}
impl<const N: usize, S: Scheduler<N>, R: Table<N>> Controller<N> for Managed<S, R> {
    fn new(entries: [usize; N]) -> Self {
        Self {
            scheduler: S::default(),
            handlers: R::new(entries),
        }
    }
    fn entry(&self, id: Id) -> Option<usize> {
        self.handlers.lookup(id)
    }
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.handlers.register(id, entry)
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        self.handlers.unregister(id, |k| self.scheduler.busy(k))
    }
    fn busy(&self, id: Id) -> bool {
        self.scheduler.busy(id)
    }
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        self.handlers.lookup(id).ok_or(id)?;
        self.scheduler.post(id, sp)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        self.scheduler.complete()
    }
}

pub struct Direct;
impl<const N: usize> Dispatcher<N> for Direct {
    fn post<C: Controller<N>>(c: &mut C, id: Id, sp: usize) -> Result<Option<usize>, Id> {
        Ok(c.post(id, sp)?.map(|chosen| Self::resume(c, chosen)))
    }
    fn resume<C: Controller<N>>(c: &C, id: Id) -> usize {
        c.entry(id).expect("busy event must remain registered")
    }
}
