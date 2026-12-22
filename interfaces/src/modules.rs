//! Shared-stack contracts. N includes the immutable idle slot at index zero.
use super::Id;

#[derive(Debug, PartialEq, Eq)]
pub enum RegisterError {
    Invalid,
    Busy,
    Missing,
}

/// Rejection must leave both the active stack and waiting order unchanged.
pub trait Scheduler<const N: usize>: Default {
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id>;
    fn complete(&mut self) -> Option<(usize, Option<Id>)>;
    fn busy(&self, id: Id) -> bool;
}

pub trait Table<const N: usize>: Sized {
    fn new(entries: [usize; N]) -> Self;
    fn lookup(&self, id: Id) -> Option<usize>;
    fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>;
    fn unregister(&mut self, id: Id, busy: impl FnOnce(Id) -> bool) -> Result<(), RegisterError>;
}

/// The controller alone may mutate the table while events are pending.
pub trait Controller<const N: usize>: Sized {
    fn new(entries: [usize; N]) -> Self;
    fn entry(&self, id: Id) -> Option<usize>;
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>;
    fn remove(&mut self, id: Id) -> Result<(), RegisterError>;
    fn busy(&self, id: Id) -> bool;
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id>;
    fn complete(&mut self) -> Option<(usize, Option<Id>)>;
}

/// Only resolve a callback. The port owns validation and hardware frame writes.
pub trait Dispatcher<const N: usize> {
    fn post<C: Controller<N>>(c: &mut C, id: Id, sp: usize) -> Result<Option<usize>, Id>;
    fn resume<C: Controller<N>>(c: &C, id: Id) -> usize;
}
