#![no_std]
#![forbid(unsafe_code)]
//! A device-side actor. It receives neither the endpoint nor its channel.
use tt_contracts::transfer::{Loan, Stopped};

pub struct Writer<'a> {
    lease: Loan<'a, 1>,
    pending: Option<u8>,
}

impl<'a> Writer<'a> {
    pub fn new(lease: Loan<'a, 1>, value: u8) -> Self {
        Self {
            lease,
            pending: Some(value),
        }
    }
    pub fn write(&mut self) -> Option<()> {
        self.lease.bytes()[0] = self.pending.take()?;
        Some(())
    }
    pub fn stop(self) -> Result<Stopped<'a, 1>, Self> {
        if self.pending.is_some() {
            Err(self)
        } else {
            Ok(self.lease.stop())
        }
    }
}
