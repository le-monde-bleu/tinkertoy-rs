//! Optional single-core owners. Serialize mutations with the port's IRQ discipline.
use crate::{
    events::{RegisterError, Registry},
    kernel::{OnCreate, Policy},
    runtime::{Events, Id},
};
use core::sync::atomic::{AtomicUsize, Ordering};

/// Neither the registry nor the busy predicate is provided by the caller after construction.
/// ```compile_fail
/// use tinkertoy_rs::{identity::EventOwner,kernel::{Fifo,Cooperative},runtime::Id};
/// let mut a=EventOwner::<Fifo,Cooperative>::new([1,2,3,4]);
/// a.unregister(Id(2), |_| false);
/// ```
pub struct EventOwner<P, H> {
    table: Registry<4>,
    events: Events<P, H>,
}
impl<P: Policy<Id>, H: OnCreate<Id, P>> EventOwner<P, H> {
    pub fn new(entries: [usize; 4]) -> Self {
        Self {
            table: Registry::new(entries),
            events: Events::new(),
        }
    }
    pub fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.table.register(id, entry)
    }
    pub fn unregister(&mut self, id: Id) -> Result<(), RegisterError> {
        self.table.unregister(id, |i| self.events.busy(i))
    }
    /// Start immediately or defer. A pending event carries only its ID.
    pub fn post(&mut self, id: Id, sp: usize) -> Result<Option<usize>, Id> {
        let entry = self.table.lookup(id).ok_or(id)?;
        Ok(self.events.post(id, sp)?.map(|_| entry))
    }
    pub fn complete(&mut self) -> Option<(usize, Option<usize>)> {
        let (sp, next) = self.events.complete()?;
        Some((
            sp,
            next.map(|id| self.table.lookup(id).expect("busy event remains bound")),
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
