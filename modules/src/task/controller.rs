//! Bounded logical records. A slot number is not a generation-safe handle.
use super::{Finalize, MutableLevel, Recyclable, State, Status, Task};

/// Downstream records opt into logical removal. Not a physical stack release proof.
pub trait Retirable: Status {}
impl<B, P: Status, I> Retirable for Task<Recyclable<B>, P, I> {}

#[derive(Debug, PartialEq, Eq)]
pub enum CreateError<E> {
    Full,
    Init(E),
    NotReady,
    Rejected,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Missing,
    Busy,
    InvalidState,
    InvalidLevel,
}

pub struct Controller<T, const N: usize> {
    tasks: [Option<T>; N],
}

impl<T, const N: usize> Default for Controller<T, N> {
    fn default() -> Self {
        Self {
            tasks: [const { None }; N],
        }
    }
}

impl<T: Status, const N: usize> Controller<T, N> {
    pub fn get(&self, slot: usize) -> Option<&T> {
        self.tasks.get(slot)?.as_ref()
    }

    /// The factory owns acquisition and rollback via Drop. Admission must leave
    /// external state unchanged on refusal. Nothing fallible follows acceptance.
    pub fn create<E>(
        &mut self,
        build: impl FnOnce(usize) -> Result<T, E>,
        admit: impl FnOnce(usize, &T) -> bool,
    ) -> Result<usize, CreateError<E>> {
        let (slot, place) = self
            .tasks
            .iter_mut()
            .enumerate()
            .find(|(_, entry)| entry.is_none())
            .ok_or(CreateError::Full)?;
        let task = build(slot).map_err(CreateError::Init)?;
        if task.state() != State::Ready {
            return Err(CreateError::NotReady);
        }
        if !admit(slot, &task) {
            return Err(CreateError::Rejected);
        }
        *place = Some(task);
        Ok(slot)
    }

    /// Apply a lifecycle decision without exposing a mutable slot to the caller.
    pub fn transition(&mut self, slot: usize, next: State) -> Result<(), Error> {
        use State::*;
        let current = self.get(slot).ok_or(Error::Missing)?.state();
        match (current, next) {
            (Ready, Running) => {
                if self.tasks.iter().flatten().any(|t| t.state() == Running) {
                    return Err(Error::Busy);
                }
            }
            (Running, Ready | Blocked) | (Blocked, Ready) => {}
            _ => return Err(Error::InvalidState),
        }
        self.tasks[slot].as_mut().unwrap().set_state(next);
        Ok(())
    }

    pub fn set_priority(&mut self, slot: usize, level: u8) -> Result<(), Error>
    where
        T: MutableLevel,
    {
        let task = self
            .tasks
            .get_mut(slot)
            .and_then(Option::as_mut)
            .ok_or(Error::Missing)?;
        if !task.set_level(level) {
            return Err(Error::InvalidLevel);
        }
        Ok(())
    }

    /// Withdraw any outstanding references before consuming this logical record.
    pub fn retire(
        &mut self,
        slot: usize,
        withdraw: impl FnOnce(usize, &T) -> bool,
        finish: impl Finalize<T>,
    ) -> Result<(), Error>
    where
        T: Retirable,
    {
        let task = self.get(slot).ok_or(Error::Missing)?;
        if !matches!(task.state(), State::Ready | State::Blocked) || !withdraw(slot, task) {
            return Err(Error::Busy);
        }
        finish.finish(self.tasks[slot].take().unwrap());
        Ok(())
    }
}

/// Publish only ready records after admission. Rejection must not publish;
/// once admitted, commit cannot fail. Withdraw before finalizing a non-running
/// record exactly once. A rejected withdrawal must retain the record.
pub trait Lifecycle<T: Status> {
    fn create<E>(
        &mut self,
        build: impl FnOnce(usize) -> Result<T, E>,
        admit: impl FnOnce(usize, &T) -> bool,
    ) -> Result<usize, CreateError<E>>;
    fn retire(
        &mut self,
        slot: usize,
        withdraw: impl FnOnce(usize, &T) -> bool,
        finish: impl Finalize<T>,
    ) -> Result<(), Error>
    where
        T: Retirable;
}
impl<T: Status, const N: usize> Lifecycle<T> for Controller<T, N> {
    fn create<E>(
        &mut self,
        build: impl FnOnce(usize) -> Result<T, E>,
        admit: impl FnOnce(usize, &T) -> bool,
    ) -> Result<usize, CreateError<E>> {
        self.create(build, admit)
    }
    fn retire(
        &mut self,
        slot: usize,
        withdraw: impl FnOnce(usize, &T) -> bool,
        finish: impl Finalize<T>,
    ) -> Result<(), Error>
    where
        T: Retirable,
    {
        self.retire(slot, withdraw, finish)
    }
}
