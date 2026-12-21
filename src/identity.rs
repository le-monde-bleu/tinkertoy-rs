//! One owner pairs a fresh scheduler with exactly one event table.
//! No operation accepts an external busy predicate.
use crate::{
    events::{RegisterError, Registry},
    kernel::{OnCreate, Policy},
    runtime::{Events, Id},
};
use core::sync::atomic::{AtomicUsize, Ordering};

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
impl<P: Policy<Id>, H: OnCreate<Id, P>, R: Lookup> Domain<Events<P, H>, R> {
    pub fn bind(table: R) -> Self {
        Self {
            table,
            events: Events::new(),
        }
    }
    pub fn lookup(&self, id: Id) -> Option<usize> {
        self.table.lookup(id)
    }
    pub fn busy(&self, id: Id) -> bool {
        self.events.busy(id)
    }
    pub fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>
    where
        R: Replace,
    {
        self.table.replace(id, entry)
    }
    pub fn unregister(&mut self, id: Id) -> Result<(), RegisterError>
    where
        R: Remove,
    {
        if self.events.busy(id) {
            return Err(RegisterError::Busy);
        }
        self.table.clear(id)
    }
    pub fn try_post(&mut self, id: Id, sp: usize) -> Result<Option<usize>, PostError> {
        let entry = self.lookup(id).ok_or(PostError::Missing)?;
        Ok(self
            .events
            .post(id, sp)
            .map_err(|_| PostError::Full)?
            .map(|_| entry))
    }
    pub fn post(&mut self, id: Id, sp: usize) -> Result<Option<usize>, Id> {
        self.try_post(id, sp).map_err(|_| id)
    }
    /// ARM must wait until the old frame borrow ends to materialize the sibling.
    pub fn complete_id(&mut self) -> Option<(usize, Option<Id>)> {
        self.events.complete()
    }
    pub fn complete(&mut self) -> Option<(usize, Option<usize>)> {
        let (sp, next) = self.complete_id()?;
        Some((
            sp,
            next.map(|id| self.lookup(id).expect("busy event remains bound")),
        ))
    }
}

/// One outstanding operation per owner. The owner must outlive task slot recycling.
/// Tickets can travel through an interrupt queue. They do not authorize raw memory access.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ticket {
    domain: usize,
    serial: u32,
}

pub struct Requests<const LIMIT: u32 = { u32::MAX }> {
    domain: usize,
    serial: u32,
    pending: bool,
}
impl<const LIMIT: u32> Requests<LIMIT> {
    /// Domain numbers are never recycled within this boot.
    pub fn new() -> Option<Self> {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let domain = NEXT
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |n| n.checked_add(1))
            .ok()?;
        Some(Self {
            domain,
            serial: 0,
            pending: false,
        })
    }
    pub fn begin(&mut self) -> Option<Ticket> {
        if self.pending || self.serial == LIMIT {
            return None;
        }
        self.serial += 1;
        self.pending = true;
        Some(Ticket {
            domain: self.domain,
            serial: self.serial,
        })
    }
    pub fn cancel(&mut self) -> bool {
        core::mem::take(&mut self.pending)
    }
    pub fn accept(&mut self, t: Ticket) -> bool {
        self.pending && t.domain == self.domain && t.serial == self.serial && self.cancel()
    }
}
