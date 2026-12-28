//! One serialized producer and one bounded result slot per client.
#![no_std]
#![forbid(unsafe_code)]
use tt_contracts::transfer::{Channel, Loan, Notice, Phase, Stopped, Tagged};

use tt_contracts::{identity::Ticket, request::Ring, transfer::Transport};

// A loan cannot be writable and stopped at the same time.
#[derive(Default)]
enum Lease<'a> {
    #[default]
    Home,
    Writing(Loan<'a, 1>),
    Stopped(Stopped<'a, 1>),
}
struct Lane<'a, Q: Transport<Ticket>> {
    device: Channel<'a, Tagged, 1, Q>,
    lease: Lease<'a>,
    id: u16,
    wrote: bool,
    notified: bool,
    result: Option<u8>,
}
impl<'a, Q: Transport<Ticket>> Lane<'a, Q> {
    fn new(buf: &'a mut [u8; 1]) -> Self {
        Self {
            device: Channel::new(buf).unwrap(),
            lease: Lease::Home,
            id: 0,
            wrote: false,
            notified: false,
            result: None,
        }
    }
    fn begin(&mut self, id: u16) -> Option<()> {
        if self.id != 0 {
            return None;
        }
        self.lease = Lease::Writing(self.device.submit().ok()?);
        self.id = id;
        self.wrote = false;
        self.notified = false;
        Some(())
    }
    fn event(&mut self, op: u8, v: u8) -> Option<()> {
        match op {
            2 if !self.wrote && v <= 125 => {
                let Lease::Writing(loan) = &mut self.lease else {
                    return None;
                };
                loan.bytes()[0] = v;
                self.wrote = true;
            }
            3 if (self.wrote || self.device.phase() == Phase::Retiring)
                && matches!(self.lease, Lease::Writing(_)) =>
            {
                let Lease::Writing(loan) = core::mem::take(&mut self.lease) else {
                    unreachable!()
                };
                self.lease = Lease::Stopped(loan.stop());
            }
            4 if matches!(self.lease, Lease::Stopped(_)) => {
                let Lease::Stopped(loan) = core::mem::take(&mut self.lease) else {
                    unreachable!()
                };
                self.device.give_back(loan).ok().expect("same lane");
            }
            5 if self.wrote && !self.notified => {
                if !matches!(self.device.advance_device(), Notice::Queued) {
                    return None;
                }
                self.notified = true;
            }
            6 if self.device.cancel() => {}
            _ => return None,
        }
        if let Some([v]) = self.device.poll() {
            self.result = Some(v)
        }
        if self.device.phase() == Phase::Free && self.result.is_none() {
            self.id = 0;
        }
        Some(())
    }
}

/// Wire indices increase across all clients in one boot. No second ticket issuer.
pub type Sessions<'a, const N: usize> = WithQueue<'a, N, Ring<Ticket>>;
pub struct WithQueue<'a, const N: usize, Q: Transport<Ticket>> {
    lanes: [Lane<'a, Q>; N],
    last: u16,
}
impl<'a, const N: usize, Q: Transport<Ticket>> WithQueue<'a, N, Q> {
    pub fn new(buffers: &'a mut [[u8; 1]; N]) -> Self {
        let mut iter = buffers.iter_mut();
        Self {
            lanes: core::array::from_fn(|_| Lane::new(iter.next().unwrap())),
            last: 0,
        }
    }
    pub fn command(&mut self, op: u8, id: u16, value: u8) -> bool {
        if id == 0 {
            return false;
        }
        if op == 1 {
            if self.last.checked_add(1) != Some(id) {
                return false;
            }
            if self
                .lanes
                .get_mut(value as usize)
                .and_then(|l| l.begin(id))
                .is_none()
            {
                return false;
            }
            self.last = id;
            return true;
        }
        self.lanes
            .iter_mut()
            .find(|l| l.id == id)
            .and_then(|l| l.event(op, value))
            .is_some()
    }
    /// Preserve the result if the downstream staging pool refuses it.
    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        let lane = self.lanes.iter_mut().find(|l| l.id == id)?;
        let sample = lane.result?;
        let staged = stage(sample)?;
        lane.result = None;
        lane.id = 0;
        Some((sample, staged))
    }
    pub fn take(&mut self, id: u16) -> Option<u8> {
        self.try_consume(id, |_| Some(())).map(|r| r.0)
    }
}

impl<'a, Q: Transport<Ticket>> WithQueue<'a, 2, Q> {
    /// Same issuance order and lifetime as new, without a temporary lane array.
    pub fn pair([a, b]: &'a mut [[u8; 1]; 2]) -> Self {
        Self {
            lanes: [Lane::new(a), Lane::new(b)],
            last: 0,
        }
    }
}

/// A serial command consumer sees values only. A refused stage leaves the result pending.
pub trait Session {
    fn command(&mut self, op: u8, id: u16, value: u8) -> bool;
    fn try_consume<T>(&mut self, id: u16, stage: impl FnOnce(u8) -> Option<T>) -> Option<(u8, T)>;
}

impl<const N: usize, Q: Transport<Ticket>> Session for WithQueue<'_, N, Q> {
    fn command(&mut self, op: u8, id: u16, value: u8) -> bool {
        WithQueue::command(self, op, id, value)
    }
    fn try_consume<T>(&mut self, id: u16, stage: impl FnOnce(u8) -> Option<T>) -> Option<(u8, T)> {
        WithQueue::try_consume(self, id, stage)
    }
}

/// One serialized command stream per boot. Never reconnect a fresh instance
/// to a stream that can still deliver old commands. No independent writer.
pub struct ClosedSession<const N: usize> {
    last: u16,
    slots: [Slot; N],
}

#[derive(Default, Clone, Copy)]
struct Slot {
    id: u16,
    value: Option<u8>,
    stopped: bool,
    returned: bool,
    notified: bool,
    cancelled: bool,
}

impl Slot {
    fn ready(&self) -> bool {
        self.returned && self.notified
    }

    fn event(&mut self, op: u8, value: u8) -> bool {
        if self.ready() {
            return false;
        }
        match op {
            2 if !self.stopped && self.value.is_none() && value <= 125 => self.value = Some(value),
            3 if !self.stopped && (self.value.is_some() || self.cancelled) => self.stopped = true,
            4 if self.stopped && !self.returned => self.returned = true,
            5 if self.value.is_some() && !self.notified => self.notified = true,
            6 if !self.cancelled => self.cancelled = true,
            _ => return false,
        }
        // Cancellation revokes delivery, not the outstanding write.
        if self.cancelled && self.returned {
            self.id = 0;
        }
        true
    }
}

impl<const N: usize> Default for ClosedSession<N> {
    fn default() -> Self {
        Self {
            last: 0,
            slots: [Slot::default(); N],
        }
    }
}

impl<const N: usize> Session for ClosedSession<N> {
    fn command(&mut self, op: u8, id: u16, value: u8) -> bool {
        if id == 0 {
            return false;
        }
        if op == 1 {
            let Some(slot) = self.slots.get_mut(value as usize) else {
                return false;
            };
            if self.last.checked_add(1) != Some(id) || slot.id != 0 {
                return false;
            }
            *slot = Slot {
                id,
                ..Slot::default()
            };
            self.last = id;
            return true;
        }
        self.slots
            .iter_mut()
            .find(|s| s.id == id)
            .is_some_and(|s| s.event(op, value))
    }

    fn try_consume<T>(&mut self, id: u16, stage: impl FnOnce(u8) -> Option<T>) -> Option<(u8, T)> {
        let slot = self
            .slots
            .iter_mut()
            .find(|s| id != 0 && s.id == id && s.ready())?;
        let value = slot.value?;
        let staged = stage(value)?;
        slot.id = 0;
        Some((value, staged))
    }
}
