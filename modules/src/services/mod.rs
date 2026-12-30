//! Bounded services.

pub mod full;
pub mod local;

pub mod notification;
pub mod pool;
pub mod requests;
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

/// Accumulate one fixed-length frame across nonblocking reads.
/// No device, protocol or task ownership is implied.
pub struct FrameReceiver<const N: usize> {
    buf: [u8; N],
    pos: usize,
}
impl<const N: usize> Default for FrameReceiver<N> {
    fn default() -> Self {
        const { assert!(N > 0, "empty frame") }
        Self {
            buf: [0; N],
            pos: 0,
        }
    }
}
impl<const N: usize> FrameReceiver<N> {
    /// Decode complete frames synchronously. Rejected frames are consumed.
    /// Stop at the first accepted frame, preserving unread bytes in the source.
    pub fn receive<T>(
        &mut self,
        mut read: impl FnMut() -> Option<u8>,
        mut decode: impl FnMut(&[u8; N]) -> Option<T>,
    ) -> Option<T> {
        while let Some(b) = read() {
            self.buf[self.pos] = b;
            self.pos += 1;
            if self.pos == N {
                self.pos = 0;
                if let Some(value) = decode(&self.buf) {
                    return Some(value);
                }
            }
        }
        None
    }
}
