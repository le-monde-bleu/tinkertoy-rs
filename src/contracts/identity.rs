//! One owner pairs a fresh scheduler with exactly one event table.
//! No operation accepts an external busy predicate.
use crate::interfaces::modules::Scheduler;
use crate::{
    events::{RegisterError, Registry},
    kernel::{OnCreate, Policy},
    runtime::{Events, Id},
};

pub trait Lookup {
    fn lookup(&self, id: Id) -> Option<usize>;
}
pub trait Replace: Lookup {
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>;
}
pub trait Remove: Replace {
    /// Only called by the domain after checking its own scheduler.
    fn clear(&mut self, id: Id) -> Result<(), RegisterError>;
}
impl Lookup for Registry<4> {
    fn lookup(&self, id: Id) -> Option<usize> {
        Registry::lookup(self, id)
    }
}
impl Replace for Registry<4> {
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.register(id, entry)
    }
}
impl Remove for Registry<4> {
    fn clear(&mut self, id: Id) -> Result<(), RegisterError> {
        self.clear_idle_checked(id)
    }
}
/// Read-only binding computed from a static entry list.
pub struct Fixed<F>(pub F);
impl<F: Fn() -> [usize; 4]> Lookup for Fixed<F> {
    fn lookup(&self, id: Id) -> Option<usize> {
        (self.0)().get(id.0 as usize).copied().filter(|x| *x != 0)
    }
}
pub struct Editable(pub Registry<4>);
impl Lookup for Editable {
    fn lookup(&self, id: Id) -> Option<usize> {
        self.0.lookup(id)
    }
}
impl Replace for Editable {
    fn replace(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.0.register(id, entry)
    }
}

/// The scheduling policy and preemption hook are type parameters of Events.
/// A supplied table must preserve other slots and the reserved idle entry.
/// ```compile_fail,E0277
/// use tinkertoy_rs::{identity::{Domain,Editable},events::Registry,runtime::{Valve,Id}};
/// let mut d=Domain::<Valve,_>::bind(Editable(Registry::new([1;4])));
/// d.unregister(Id(1));
/// ```
/// ```compile_fail,E0382
/// use tinkertoy_rs::{identity::Domain,events::Registry,runtime::Valve};
/// let table=Registry::new([1;4]);
/// let a=Domain::<Valve,_>::bind(table);
/// let b=Domain::<Valve,_>::bind(table);
/// ```
/// ```compile_fail,E0061
/// use tinkertoy_rs::{identity::EventOwner,kernel::{Fifo,Cooperative},runtime::Id};
/// let mut a=EventOwner::<Fifo,Cooperative>::new([1,2,3,4]);
/// a.unregister(Id(2), |_| false);
/// ```
pub struct Domain<S, R> {
    table: R,
    events: S,
    // Independent of the scheduler's busy hint. Accepted occurrences include
    // queued siblings and suspended parents until their own completion.
    live: [u8; 4],
    frames: [Id; 4],
    depth: u8,
}
pub type EventOwner<P, H> = Domain<Events<P, H>, Registry<4>>;
impl<P: Policy<Id>, H: OnCreate<Id, P>> EventOwner<P, H> {
    pub fn new(entries: [usize; 4]) -> Self {
        Self::bind(Registry::new(entries))
    }
}

#[derive(Debug, PartialEq, Eq)]
pub enum PostError {
    Missing,
    Full,
}
impl<S: Scheduler<4>, R: Lookup> Domain<S, R> {
    pub fn bind(table: R) -> Self {
        Self {
            table,
            events: S::default(),
            live: [0; 4],
            frames: [Id(0); 4],
            depth: 0,
        }
    }
    pub fn lookup(&self, id: Id) -> Option<usize> {
        self.table.lookup(id)
    }
    pub fn busy(&self, id: Id) -> bool {
        self.live.get(id.0 as usize).is_some_and(|n| *n != 0) || self.events.busy(id)
    }
    pub fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>
    where
        R: Replace,
    {
        self.table.replace(id, entry)
    }
    /// Stable binding for clients that require an idle cutover.
    /// register remains the explicit late-binding operation for queued events.
    pub fn rebind_idle(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>
    where
        R: Replace,
    {
        if self.busy(id) {
            return Err(RegisterError::Busy);
        }
        self.table.replace(id, entry)
    }
    pub fn unregister(&mut self, id: Id) -> Result<(), RegisterError>
    where
        R: Remove,
    {
        if self.busy(id) {
            return Err(RegisterError::Busy);
        }
        self.table.clear(id)
    }
    pub fn try_post(&mut self, id: Id, sp: usize) -> Result<Option<usize>, PostError> {
        let entry = self.lookup(id).ok_or(PostError::Missing)?;
        let count = self.live.get_mut(id.0 as usize).ok_or(PostError::Missing)?;
        if self.depth as usize == self.frames.len() || *count == u8::MAX {
            return Err(PostError::Full);
        }
        let start = self.events.post(id, sp).map_err(|_| PostError::Full)?;
        *count += 1;
        if let Some(next) = start {
            assert_eq!(next, id);
            self.frames[self.depth as usize] = id;
            self.depth += 1;
            Ok(Some(entry))
        } else {
            Ok(None)
        }
    }
    pub fn post(&mut self, id: Id, sp: usize) -> Result<Option<usize>, Id> {
        self.try_post(id, sp).map_err(|_| id)
    }
    /// ARM must wait until the old frame borrow ends to materialize the sibling.
    pub fn complete_id(&mut self) -> Option<(usize, Option<Id>)> {
        let (sp, next) = self.events.complete()?;
        self.depth = self
            .depth
            .checked_sub(1)
            .expect("completion without active frame");
        let top = &mut self.frames[self.depth as usize];
        self.live[top.0 as usize] -= 1;
        if let Some(id) = next {
            assert!(self.live[id.0 as usize] > 0);
            *top = id;
            self.depth += 1;
        }
        Some((sp, next))
    }
    pub fn complete(&mut self) -> Option<(usize, Option<usize>)> {
        let (sp, next) = self.complete_id()?;
        Some((
            sp,
            next.map(|id| self.lookup(id).expect("busy event remains bound")),
        ))
    }
}

#[cfg(not(feature = "contracts"))]
#[path = "tickets.rs"]
mod tickets;
#[cfg(not(feature = "contracts"))]
pub use tickets::{Requests, Ticket};
#[cfg(feature = "contracts")]
pub use tt_contracts::identity::{Requests, Ticket};
