//! Bounded synchronous services.

pub mod notification;
pub mod task;
pub mod typed;

/// Only expose the prefix reported by the selected handler. Reject oversized replies.
pub fn invoke<'a, const IN: usize>(
    input: &[u8; IN],
    output: &'a mut [u8],
    run: impl FnOnce(&[u8; IN], &mut [u8]) -> Option<usize>,
) -> Option<&'a [u8]> {
    let len = run(input, output)?;
    output.get(..len)
}

pub use crate::dispatcher::{Decision, Request, Service};
pub use crate::syscall::Call;

/// Minimal loopback provider for bringing up a service port.
pub struct Loopback;

impl Service for Loopback {
    fn handle(value: u32) -> u32 {
        value
    }
}
