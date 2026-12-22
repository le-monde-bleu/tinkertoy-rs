//! Serialized one-buffer transfers. The built-in software endpoint generates
//! notices, while the device holds the only writable borrow of the buffer.
//! This models protocol ordering, not a physical DMA stop or cache flush.
use crate::{
    identity::{Requests, Ticket},
    request::{Queue, Ring, Shift},
};

mod sealed {
    pub trait Mode {}
    pub trait Fifo {}
}
pub trait Transport<T: Copy>: Queue<T> + sealed::Fifo {}
impl<T: Copy, Q: Queue<T> + sealed::Fifo> Transport<T> for Q {}
pub trait Protocol: sealed::Mode {
    type Record: Copy;
    fn record(id: Ticket) -> Self::Record;
    fn matches(record: Self::Record, live: Ticket) -> bool;
    const RETIRE: Retirement;
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Retirement {
    Tagged,
    Single,
    Drain,
}
pub struct Tagged;
pub struct OneShot;
pub struct Draining;
impl sealed::Mode for Tagged {}
impl Protocol for Tagged {
    type Record = Ticket;
    const RETIRE: Retirement = Retirement::Tagged;
    fn record(id: Ticket) -> Ticket {
        id
    }
    fn matches(record: Ticket, live: Ticket) -> bool {
        record == live
    }
}
macro_rules! raw {
    ($ty:ty,$kind:ident) => {
        impl sealed::Mode for $ty {}
        impl Protocol for $ty {
            type Record = ();
            const RETIRE: Retirement = Retirement::$kind;
            fn record(_: Ticket) {}
            fn matches(_: (), _: Ticket) -> bool {
                true
            }
        }
    };
}
raw!(OneShot, Single);
raw!(Draining, Drain);

// Only these two private, bounded queues guarantee that flushing terminates
// and that no untagged record can be shared with another endpoint.
impl<T> sealed::Fifo for Ring<T> {}
impl<T> sealed::Fifo for Shift<T> {}

/// The software device can modify the storage until stop consumes its lease.
/// ```compile_fail,E0382
/// use tinkertoy_rs::transfer::Loan;
/// fn invalid(mut loan:Loan<'_,1>){
///     let returned=loan.stop();
///     loan.bytes()[0]=1;
/// }
/// ```
#[must_use]
pub struct Loan<'a, const N: usize> {
    id: Ticket,
    bytes: &'a mut [u8; N],
}
#[must_use]
#[derive(Debug)]
pub struct Stopped<'a, const N: usize>(Ticket, &'a mut [u8; N]);
impl<'a, const N: usize> Loan<'a, N> {
    pub fn bytes(&mut self) -> &mut [u8; N] {
        self.bytes
    }
    pub fn stop(self) -> Stopped<'a, N> {
        Stopped(self.id, self.bytes)
    }
}

#[derive(Debug, PartialEq, Eq)]
pub enum Refusal {
    Busy,
    Exhausted,
}
#[derive(Debug, PartialEq, Eq)]
pub enum Notice {
    Queued,
    Backpressure,
    Closed,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Phase {
    Free,
    Waiting,
    Retiring,
}

struct Pending {
    id: Ticket,
    waiting: bool,
    emitted: bool,
    ended: bool,
}

/// A single endpoint, including its source of terminal events. No public
/// operation turns an arbitrary raw interrupt into a terminal notification.
/// advance_device simulates one action by this endpoint, not an ISR adapter.
///
/// ```compile_fail,E0499
/// use tinkertoy_rs::transfer::{Channel,OneShot};
/// let mut bytes=[0u8;1];
/// let mut a=Channel::<OneShot>::new(&mut bytes).unwrap();
/// let mut b=Channel::<OneShot>::new(&mut bytes).unwrap();
/// let _=a.submit();
/// ```
pub struct Channel<
    'a,
    P: Protocol,
    const N: usize = 1,
    Q = Ring<<P as Protocol>::Record>,
    const L: u32 = { u32::MAX },
> {
    ids: Requests<L>,
    active: Option<Pending>,
    home: Option<&'a mut [u8; N]>,
    queue: Q,
    mode: core::marker::PhantomData<P>,
}
impl<'a, P: Protocol, const N: usize, Q: Transport<P::Record>, const L: u32>
    Channel<'a, P, N, Q, L>
{
    pub fn new(bytes: &'a mut [u8; N]) -> Option<Self> {
        Some(Self {
            ids: Requests::new()?,
            active: None,
            home: Some(bytes),
            queue: Q::default(),
            mode: core::marker::PhantomData,
        })
    }
    pub fn phase(&self) -> Phase {
        match self.active.as_ref() {
            None => Phase::Free,
            Some(p) if p.waiting => Phase::Waiting,
            _ => Phase::Retiring,
        }
    }
    pub fn returned(&self) -> bool {
        self.home.is_some()
    }
    pub fn submit(&mut self) -> Result<Loan<'a, N>, Refusal> {
        if self.active.is_some() {
            return Err(Refusal::Busy);
        }
        let id = self.ids.begin().ok_or(Refusal::Exhausted)?;
        let bytes = self.home.take().expect("free requires returned storage");
        bytes.fill(0);
        self.active = Some(Pending {
            id,
            waiting: true,
            emitted: false,
            ended: false,
        });
        Ok(Loan { id, bytes })
    }
    /// Simulated terminal event. A full queue does not consume the event.
    pub fn advance_device(&mut self) -> Notice {
        let Some(p) = self.active.as_mut() else {
            return Notice::Closed;
        };
        if P::RETIRE == Retirement::Single && p.emitted {
            return Notice::Closed;
        }
        if !self.queue.push(P::record(p.id)) {
            return Notice::Backpressure;
        }
        p.emitted = true;
        Notice::Queued
    }
    /// Failure preserves the exact lease for delivery to its owner.
    pub fn give_back(&mut self, loan: Stopped<'a, N>) -> Result<(), Stopped<'a, N>> {
        if self.active.as_ref().map(|p| p.id) != Some(loan.0) || self.home.is_some() {
            return Err(loan);
        }
        self.home = Some(loan.1);
        self.retire();
        Ok(())
    }
    pub fn cancel(&mut self) -> bool {
        let Some(p) = self.active.as_mut() else {
            return false;
        };
        if !core::mem::take(&mut p.waiting) {
            return false;
        }
        self.retire();
        true
    }
    fn retire(&mut self) {
        if self.home.is_none() {
            return;
        }
        if let Some(p) = &self.active {
            if !p.waiting
                && (P::RETIRE == Retirement::Tagged || (P::RETIRE == Retirement::Single && p.ended))
            {
                self.close();
            }
        }
    }
    fn close(&mut self) {
        // Removing active disables generation before any queued raw duplicates
        // are drained. The software endpoint has no other producer.
        self.active = None;
        self.ids.cancel();
        if P::RETIRE == Retirement::Drain {
            self.flush()
        }
    }
    fn flush(&mut self) {
        while self.queue.pop().is_some() {}
    }
    /// Explicit endpoint reset. A live wait must first be revoked. A reset
    /// cannot retrieve storage still held by the driver.
    pub fn reset(&mut self) -> bool {
        if self.home.is_none() || self.phase() == Phase::Waiting {
            return false;
        }
        self.close();
        if P::RETIRE != Retirement::Drain {
            self.flush()
        }
        true
    }
    /// Process at most one record. Commit exactly once, after both the end
    /// indication and the return. Callbacks run only after this method returns.
    pub fn poll(&mut self) -> Option<[u8; N]> {
        let notice = self.queue.pop();
        let p = self.active.as_mut()?;
        if notice.is_some_and(|n| P::matches(n, p.id)) {
            p.ended = true
        }
        if !p.waiting {
            self.retire();
            return None;
        }
        if !p.ended {
            return None;
        }
        let result = **self.home.as_ref()?;
        self.close();
        Some(result)
    }
}
impl<Q: Transport<Ticket>, const N: usize, const L: u32> Channel<'_, Tagged, N, Q, L> {
    /// An opaque notification may be copied or delayed, but grants no write access.
    pub fn notification(&self) -> Option<Ticket> {
        self.active.as_ref().filter(|p| p.emitted).map(|p| p.id)
    }
    pub fn replay(&mut self, id: Ticket) -> bool {
        self.queue.push(id)
    }
}
impl<Q: Transport<()>, const N: usize, const L: u32> Channel<'_, Draining, N, Q, L> {
    pub fn drain(&mut self) -> bool {
        if self.phase() != Phase::Retiring || !self.returned() {
            return false;
        }
        self.close();
        true
    }
}
