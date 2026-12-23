//! One serialized producer and one bounded result slot per client.
#![no_std]
#![forbid(unsafe_code)]
use tt_contracts::transfer::{Channel, Loan, Notice, Phase, Stopped, Tagged};

pub struct Lane<'a> {
    device: Channel<'a, Tagged>,
    loan: Option<Loan<'a, 1>>,
    stopped: Option<Stopped<'a, 1>>,
    id: u16,
    wrote: bool,
    notified: bool,
    result: Option<u8>,
}
impl<'a> Lane<'a> {
    fn new(buf: &'a mut [u8; 1]) -> Self {
        Self {
            device: Channel::new(buf).unwrap(),
            loan: None,
            stopped: None,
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
        self.loan = Some(self.device.submit().ok()?);
        self.id = id;
        self.wrote = false;
        self.notified = false;
        Some(())
    }
    fn event(&mut self, op: u8, v: u8) -> Option<()> {
        match op {
            2 if !self.wrote && v <= 125 => {
                self.loan.as_mut()?.bytes()[0] = v;
                self.wrote = true;
            }
            3 if self.wrote || self.device.phase() == Phase::Retiring => {
                self.stopped = Some(self.loan.take()?.stop())
            }
            4 => self
                .device
                .give_back(self.stopped.take()?)
                .ok()
                .expect("same lane"),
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
pub struct Sessions<'a, const N: usize> {
    lanes: [Lane<'a>; N],
    last: u16,
}
impl<'a, const N: usize> Sessions<'a, N> {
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
    pub fn take(&mut self, id: u16) -> Option<u8> {
        let lane = self.lanes.iter_mut().find(|l| l.id == id)?;
        let sample = lane.result.take()?;
        lane.id = 0;
        Some(sample)
    }
}
