//! Bounded, synchronous request processing, derived from N30's Gateway port.

pub mod notification;

/// Write at most OUT bytes and return the number produced. None rejects the input.
pub trait Process<const IN: usize, const OUT: usize> {
    fn handle(input: &[u8; IN], output: &mut [u8; OUT]) -> Option<usize>;
}

/// Only expose the reported prefix, and reject an invalid length.
pub fn invoke<'a, const IN: usize, const OUT: usize, A: Process<IN, OUT>>(
    input: &[u8; IN],
    output: &'a mut [u8; OUT],
) -> Option<&'a [u8]> {
    let len = A::handle(input, output)?;
    output.get(..len)
}

/// An application asks for just the operations it uses.
pub trait Call<const ID: u8> {
    fn call(&mut self, value: u32) -> u32;
}

/// Synchronous scalar provider for the current machine ABI.
pub trait Service {
    fn handle(value: u32) -> u32;
}

/// Minimal loopback provider for bringing up a service port.
pub struct Loopback;

impl Service for Loopback {
    fn handle(value: u32) -> u32 {
        value
    }
}

/// The system supplies caller from Context, never from the service payload.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Request {
    pub caller: usize,
    pub id: u8,
    pub value: u32,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Decision {
    pub next: usize,
    pub result: u32,
}
impl Request {
    pub fn deny(self) -> Decision {
        self.resume(self.caller, u32::MAX)
    }
    pub fn resume(self, next: usize, result: u32) -> Decision {
        Decision { next, result }
    }
}
