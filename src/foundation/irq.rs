//! Serialized single-core interrupt entry and bounded, copy-only PIO.
#![forbid(unsafe_code)]
use core::{
    cell::Cell,
    sync::atomic::{AtomicU8, Ordering},
};

/// Only the boot owner can publish the initialized dispatcher. Losing
/// either permit leaves the gate closed, including during unwinding.
pub struct Gate(AtomicU8);
pub struct Init<'a>(&'a Gate);
pub struct Entry<'a>(&'a Gate);
impl Gate {
    pub const fn new() -> Self {
        Self(AtomicU8::new(0))
    }
    pub fn initialize(&self) -> Option<Init<'_>> {
        self.0
            .compare_exchange(0, 1, Ordering::Acquire, Ordering::Relaxed)
            .ok()
            .map(|_| Init(self))
    }
    pub fn enter(&self) -> Option<Entry<'_>> {
        self.0
            .compare_exchange(2, 3, Ordering::Acquire, Ordering::Relaxed)
            .ok()
            .map(|_| Entry(self))
    }
}
impl Init<'_> {
    pub fn publish(self) {
        self.0 .0.store(2, Ordering::Release)
    }
}
impl Entry<'_> {
    pub fn finish(self) {
        self.0 .0.store(2, Ordering::Release)
    }
}

/// No client pointer or callback. Only a snapshot leaves the adapter.
#[derive(Clone, Copy)]
pub struct Packet<const N: usize> {
    bytes: [u8; N],
    used: usize,
}
impl<const N: usize> Packet<N> {
    const fn empty() -> Self {
        Self {
            bytes: [0; N],
            used: 0,
        }
    }
    fn push(&mut self, b: u8) {
        self.bytes[self.used] = b;
        self.used += 1
    }
    pub fn bytes(&self) -> &[u8] {
        &self.bytes[..self.used]
    }
    /// A short read stops this batch. Never consume the next waiter's byte.
    pub fn poll(limit: usize, mut read: impl FnMut() -> Option<u8>) -> Self {
        let mut p = Self::empty();
        while p.used < limit.min(N) {
            let Some(b) = read() else { break };
            p.push(b)
        }
        p
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Phase {
    Idle,
    Receiving,
    Ready,
    Cancelled,
    Stopped,
}
/// Split-phase software producer. The only writer is Notice::byte.
/// This type is !Sync and does not implement a DMA stop protocol.
pub struct Channel<const N: usize> {
    seq: Cell<u32>,
    phase: Cell<Phase>,
    packet: Cell<Packet<N>>,
}
pub struct Request<'a, const N: usize>(Notice<'a, N>);
#[derive(Clone, Copy)]
pub struct Notice<'a, const N: usize> {
    owner: &'a Channel<N>,
    seq: u32,
}
impl<const N: usize> Channel<N> {
    pub const fn new() -> Self {
        Self {
            seq: Cell::new(0),
            phase: Cell::new(Phase::Idle),
            packet: Cell::new(Packet::empty()),
        }
    }
    pub fn start(&self) -> Option<Request<'_, N>> {
        if N == 0 || self.phase.get() != Phase::Idle {
            return None;
        }
        let seq = self.seq.get().checked_add(1)?;
        self.seq.set(seq);
        self.packet.set(Packet::empty());
        self.phase.set(Phase::Receiving);
        Some(Request(Notice { owner: self, seq }))
    }
}
impl<'a, const N: usize> Request<'a, N> {
    pub fn notice(&self) -> Notice<'a, N> {
        self.0
    }
    pub fn cancel(&self) -> bool {
        let c = self.0.owner;
        if c.phase.get() != Phase::Receiving {
            return false;
        }
        c.phase.set(Phase::Cancelled);
        true
    }
    /// Consume exactly once, after completion or acknowledged cancellation.
    pub fn retire(self) -> Result<Option<Packet<N>>, Self> {
        let c = self.0.owner;
        let result = match c.phase.get() {
            Phase::Ready => Some(c.packet.get()),
            Phase::Stopped => None,
            _ => return Err(self),
        };
        c.phase.set(Phase::Idle);
        Ok(result)
    }
}
impl<const N: usize> Notice<'_, N> {
    pub fn byte(self, b: u8) -> bool {
        let c = self.owner;
        if c.seq.get() != self.seq || c.phase.get() != Phase::Receiving {
            return false;
        }
        let mut p = c.packet.get();
        p.push(b);
        c.packet.set(p);
        if p.used == N {
            c.phase.set(Phase::Ready)
        }
        true
    }
    /// Cancel already revoked all software writes. This only drains the
    /// notification. It cannot certify cessation of a hardware bus master.
    pub fn stopped(self) -> bool {
        let c = self.owner;
        if c.seq.get() != self.seq || c.phase.get() != Phase::Cancelled {
            return false;
        }
        c.phase.set(Phase::Stopped);
        true
    }
}
