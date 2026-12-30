//! Full protection for bounded CPU loans. Keep Channel with the trusted wiring.
//! A request number identifies a response; only a returned loan proves quiescence.
use super::pool::{Complete, Error, Pool, Receiver, Ticket, Writer};
use core::{
    ptr,
    sync::atomic::{
        AtomicU32, AtomicU8,
        Ordering::{Acquire, Release},
    },
};

/// Serial matching only. The caller must issue non-repeating connection-local keys.
pub struct Endpoint<K>(Option<K>);
impl<K: Eq> Endpoint<K> {
    pub const fn new() -> Self {
        Self(None)
    }
    pub fn begin(&mut self, key: K) -> Result<(), K> {
        if self.0.is_some() {
            return Err(key);
        }
        self.0 = Some(key);
        Ok(())
    }
    /// Both response and cancellation compete for the same outstanding request.
    pub fn resolve(&mut self, key: &K) -> bool {
        self.resolve_if(key, || true)
    }
    /// An unmatched response never reaches the sink. Backpressure keeps the key live.
    pub fn resolve_if(&mut self, key: &K, accept: impl FnOnce() -> bool) -> bool {
        if self.0.as_ref() != Some(key) || !accept() {
            return false;
        }
        self.0 = None;
        true
    }
}
impl<K: Eq> Default for Endpoint<K> {
    fn default() -> Self {
        Self::new()
    }
}

enum Cpu {}
const OPEN: u8 = 0;
const SEALED: u8 = 1;
const RETURNED: u8 = 2;
const ABORTED: u8 = 3;

// Only the two storage representations below can carry return evidence.
mod private {
    use super::*;
    pub trait Mapping<P> {
        type Storage: Record;
    }
    pub trait Record {
        const EMPTY: Self;
        fn separate(&self) -> Option<&AtomicU8>;
        fn set(&self, phase: u8) {
            if let Some(cell) = self.separate() {
                cell.store(phase, Release)
            }
        }
    }
}
pub struct Separate(AtomicU8);
pub struct InSlot;
impl private::Record for Separate {
    const EMPTY: Self = Self(AtomicU8::new(OPEN));
    fn separate(&self) -> Option<&AtomicU8> {
        Some(&self.0)
    }
}
impl private::Record for InSlot {
    const EMPTY: Self = Self;
    fn separate(&self) -> Option<&AtomicU8> {
        None
    }
}

/// The producer returns ownership at publication.
pub enum Direct {}
impl Direct {
    pub fn release<const N: usize, F: private::Record>(frame: Sealed<'_, N, F>) {
        frame.give()
    }
}
/// The producer may acknowledge return separately, even after publication.
pub enum Split {}
impl Split {
    pub fn release<const N: usize>(frame: Sealed<'_, N, Separate>) {
        frame.defer().confirm()
    }
}
pub enum Auto {}
/// Full protection, including an independent return record.
pub enum All {}
pub struct Manual<F>(core::marker::PhantomData<F>);
pub trait Select<P>: private::Mapping<P> {
    type Flag: private::Record;
}
impl<P, M: private::Mapping<P>> Select<P> for M {
    type Flag = M::Storage;
}
impl private::Mapping<Direct> for Auto {
    type Storage = InSlot;
}
impl private::Mapping<Split> for Auto {
    type Storage = Separate;
}
impl<P> private::Mapping<P> for All {
    type Storage = Separate;
}
impl<P> private::Mapping<P> for Manual<Separate> {
    type Storage = Separate;
}
impl private::Mapping<Direct> for Manual<InSlot> {
    type Storage = InSlot;
}
pub type Bound<P, M, const S: usize, const N: usize> = Channel<S, N, <M as Select<P>>::Flag>;

/// In a split binding, publication alone does not acknowledge return.
/// Losing this receipt quarantines the slot.
pub struct Deferred<'a>(&'a Separate);
impl Deferred<'_> {
    pub fn confirm(self) {
        private::Record::set(self.0, RETURNED)
    }
}
impl<'a, const N: usize> Sealed<'a, N, Separate> {
    pub fn defer(self) -> Deferred<'a> {
        self.0.publish();
        Deferred(self.1)
    }
}

pub struct Channel<const S: usize, const N: usize, F: private::Record = Separate> {
    pool: Pool<Cpu, S, N>,
    signal: [F; S],
}
pub struct Loan<'a, const N: usize, F: private::Record = Separate>(Writer<'a, Cpu, N>, &'a F);
pub struct Sealed<'a, const N: usize, F: private::Record = Separate>(Complete<'a, Cpu, N>, &'a F);

impl<const S: usize, const N: usize, F: private::Record> Channel<S, N, F> {
    pub const fn new() -> Self {
        Self {
            pool: Pool::new(),
            signal: [const { F::EMPTY }; S],
        }
    }
    pub fn owner(&self) -> Option<Full<'_, S, N, { u32::MAX }, F>> {
        Full::attach(self)
    }
    /// Only pass the resulting non-copyable loan to a replaceable producer.
    pub fn lend(&self, slot: usize, sequence: u32) -> Option<Loan<'_, N, F>> {
        Some(Loan(self.pool.grant(slot, sequence)?, &self.signal[slot]))
    }
}
impl<const S: usize, const N: usize, F: private::Record> Default for Channel<S, N, F> {
    fn default() -> Self {
        Self::new()
    }
}
impl<'a, const N: usize, F: private::Record> Loan<'a, N, F> {
    pub fn push(&mut self, b: u8) -> bool {
        self.0.push(b)
    }
    pub fn finish(self) -> Result<Sealed<'a, N, F>, Self> {
        match self.0.finish() {
            Ok(done) => {
                if self.1.separate().is_none() {
                    done.mark_sealed()
                } else {
                    self.1.set(SEALED)
                }
                Ok(Sealed(done, self.1))
            }
            Err(w) => Err(Self(w, self.1)),
        }
    }
    /// Consume the only CPU writer without inventing a successful short frame.
    pub fn abort(self) {
        self.0.discard();
        self.1.set(ABORTED);
    }
}
impl<const N: usize, F: private::Record> Sealed<'_, N, F> {
    pub fn give(self) {
        self.0.publish();
        self.1.set(RETURNED);
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Request<'a> {
    identity: &'a AtomicU32,
    slot: usize,
    client: u8,
    sequence: u32,
}
impl PartialEq for Request<'_> {
    fn eq(&self, b: &Self) -> bool {
        ptr::eq(self.identity, b.identity)
            && self.slot == b.slot
            && self.sequence == b.sequence
            && self.client == b.client
    }
}
impl Eq for Request<'_> {}
impl Request<'_> {
    pub fn sequence(self) -> u32 {
        self.sequence
    }
    pub fn slot(self) -> usize {
        self.slot
    }
    pub fn client(self) -> u8 {
        self.client
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Phase {
    Free,
    Writing,
    Cancelled,
    Filled,
    Pending,
    Notified,
    Held,
    Committed,
}
use Phase::*;
/// A permanently paired receiver and return record. A lane cannot be cloned
/// or rebound. The system must route grants to the same physical bank.
pub struct Lane<'a, const N: usize, F: private::Record = Separate> {
    rx: Receiver<'a, Cpu, N>,
    signal: &'a F,
}
impl<const N: usize, F: private::Record> Channel<1, N, F> {
    pub fn bind(&self) -> Option<Lane<'_, N, F>> {
        Some(Lane {
            rx: self.pool.attach(0)?,
            signal: &self.signal[0],
        })
    }
}

/// Replace the occupied entry of a capacity-one queue. The owner keeps
/// the occupancy bit, so even a faulty provider cannot reopen a held slot.
pub trait Notices<'a>: Sized {
    fn front(&self) -> Request<'a>;
    fn offer(r: Request<'a>) -> Option<Self>;
}
impl<'a> Notices<'a> for Request<'a> {
    fn front(&self) -> Request<'a> {
        *self
    }
    fn offer(r: Request<'a>) -> Option<Self> {
        Some(r)
    }
}
struct Entry<'a, const N: usize, F> {
    signal: &'a F,
    rx: Receiver<'a, Cpu, N>,
    endpoint: Endpoint<Request<'a>>,
    active: Option<(Request<'a>, Ticket<'a, Cpu, N>)>,
    phase: Phase,
    value: [u8; N],
}
/// Not a second copy of the payload. A lost permit isolates the held value.
pub struct Delivery<'a>(Request<'a>);

/// A single notification remains reserved until commit, including retries.
/// LIMIT bounds generations per slot for verification and deployment.
pub struct Full<
    'a,
    const S: usize,
    const N: usize,
    const LIMIT: u32 = { u32::MAX },
    F: private::Record = Separate,
    Q: Notices<'a> = Request<'a>,
> {
    slots: [Entry<'a, N, F>; S],
    notice: Option<Q>,
}
impl<'a, const S: usize, const N: usize, const LIMIT: u32, F: private::Record, Q: Notices<'a>>
    Full<'a, S, N, LIMIT, F, Q>
{
    pub fn attach(channel: &'a Channel<S, N, F>) -> Option<Self> {
        // The private pool can only be attached here. Slot zero elects the sole owner.
        let mut first = Some(channel.pool.attach(0)?);
        Some(Self::from_lanes(core::array::from_fn(|i| Lane {
            rx: first
                .take()
                .unwrap_or_else(|| channel.pool.attach(i).unwrap()),
            signal: &channel.signal[i],
        })))
    }
    pub fn from_lanes(lanes: [Lane<'a, N, F>; S]) -> Self {
        const { assert!(S > 0) }
        let slots = lanes.map(|Lane { rx, signal }| Entry {
            rx,
            signal,
            endpoint: Endpoint::new(),
            active: None,
            phase: Free,
            value: [0; N],
        });
        Self {
            slots,
            notice: None,
        }
    }
    pub fn phase(&self, slot: usize) -> Option<Phase> {
        Some(self.slots.get(slot)?.phase)
    }
    pub fn notice(&self) -> Option<Request<'a>> {
        self.notice.as_ref().map(Notices::front)
    }
    pub fn issue(&mut self, slot: usize, client: u8) -> Result<Request<'a>, Error> {
        let e = self.slots.get_mut(slot).ok_or(Error::Busy)?;
        if e.phase != Free {
            return Err(Error::Busy);
        }
        let t = e.rx.request_bounded(LIMIT)?;
        let r = Request {
            identity: t.identity(),
            slot,
            client,
            sequence: t.sequence(),
        };
        assert!(e.endpoint.begin(r).is_ok());
        e.active = Some((r, t));
        e.phase = Writing;
        Ok(r)
    }
    fn entry(&mut self, r: Request<'a>) -> Option<&mut Entry<'a, N, F>> {
        let e = self.slots.get_mut(r.slot)?;
        (e.active?.0 == r).then_some(e)
    }
    pub fn cancel(&mut self, r: Request<'a>, caller: u8) -> bool {
        if caller != r.client {
            return false;
        }
        let Some(e) = self.entry(r) else { return false };
        if !e.endpoint.resolve(&r) {
            return false;
        }
        e.phase = Cancelled;
        true
    }
    fn progress(&self, r: Request<'a>) -> Option<u8> {
        use super::pool::Progress;
        let (active, t) = self.slots.get(r.slot)?.active?;
        if active != r {
            return None;
        }
        Some(match self.slots[r.slot].signal.separate() {
            Some(cell) => cell.load(Acquire),
            None => match t.progress() {
                Progress::Open => OPEN,
                Progress::Sealed => SEALED,
                Progress::Published => RETURNED,
                Progress::Discarded => ABORTED,
            },
        })
    }
    pub fn complete(&mut self, r: Request<'a>, response: u32) -> bool {
        if response != r.sequence {
            return false;
        }
        if !matches!(self.progress(r), Some(SEALED | RETURNED)) {
            return false;
        }
        let e = &mut self.slots[r.slot];
        if !e.endpoint.resolve(&r) {
            return false;
        }
        e.phase = Filled;
        true
    }
    /// Poll the trusted return path, never a caller-supplied 'stopped' flag.
    pub fn confirm_stopped(&mut self, r: Request<'a>) -> bool {
        let Some(progress) = self.progress(r) else {
            return false;
        };
        let e = &mut self.slots[r.slot];
        if !matches!(e.phase, Cancelled | Filled) {
            return false;
        }
        match progress {
            RETURNED => {
                let Some(value) = e.rx.take(e.active.unwrap().1) else {
                    return false;
                };
                if e.phase == Filled {
                    e.value = value;
                }
            }
            ABORTED if e.phase == Cancelled => {}
            _ => return false,
        }
        e.signal.set(OPEN);
        if e.phase == Cancelled {
            e.active = None;
            e.phase = Free
        } else {
            e.phase = Pending
        }
        true
    }
    pub fn notify(&mut self, r: Request<'a>) -> bool {
        if self.notice.is_some() || !self.entry(r).is_some_and(|e| e.phase == Pending) {
            return false;
        }
        let Some(next) = Q::offer(r) else {
            return false;
        };
        if next.front() != r {
            return false;
        }
        self.notice = Some(next);
        self.slots[r.slot].phase = Notified;
        true
    }
    pub fn claim(&mut self, r: Request<'a>, caller: u8) -> Option<Delivery<'a>> {
        if caller != r.client || self.notice() != Some(r) {
            return None;
        }
        let e = self.entry(r)?;
        if e.phase != Notified {
            return None;
        }
        e.phase = Held;
        Some(Delivery(r))
    }
    /// Err retains the permit for the correct owner. A consumer refusal leaves
    /// the exact same payload and notification available for a fresh claim.
    pub fn commit(
        &mut self,
        d: Delivery<'a>,
        accept: impl FnOnce(&[u8; N]) -> bool,
    ) -> Result<bool, Delivery<'a>> {
        if self.notice() != Some(d.0) {
            return Err(d);
        }
        let Some(e) = self.entry(d.0) else {
            return Err(d);
        };
        if e.phase != Held {
            return Err(d);
        }
        if !accept(&e.value) {
            e.phase = Notified;
            return Ok(false);
        }
        e.phase = Committed;
        self.notice = None;
        Ok(true)
    }
    pub fn ack_pending(&self, r: Request<'a>) -> bool {
        self.slots
            .get(r.slot)
            .is_some_and(|e| e.phase == Committed && e.active.is_some_and(|a| a.0 == r))
    }
    pub fn ack(&mut self, r: Request<'a>, caller: u8) -> bool {
        if caller != r.client || !self.ack_pending(r) {
            return false;
        }
        let e = &mut self.slots[r.slot];
        e.active = None;
        e.phase = Free;
        true
    }
}
