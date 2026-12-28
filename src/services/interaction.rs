//! Serialized UART producer, relative timer and bounded IRQ-to-task mailbox.
//! One endpoint owns one ordered wire for the whole session. Do not reconnect
//! a fresh instance to a dirty link. There is no DMA access to these buffers.
use crate::transfer::{Protocol, Retirement, Transport};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ResultKind {
    Data(u8),
    Cancelled,
    Timeout,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Message {
    pub client: u8,
    pub id: u16,
    pub result: ResultKind,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Invalid,
    Busy,
    Exhausted,
}

#[derive(Clone, Copy)]
enum Buffer {
    Free,
    Waiting { client: u8, id: u16, remaining: u16 },
    Held(Message),
}

/// SHARED permits clients 0 and 1. With two buffers they must be able to
/// overlap. Without a wire tag this requires two independent endpoints.
/// A single client may have a result held while it begins a subsequent wait.
pub struct Endpoint<P, Q, const SHARED: bool, const B: usize> {
    buffers: [Buffer; B],
    inbox: Q,
    last: u16,
    first_held: usize,
    quarantine: Option<u16>,
    protocol: core::marker::PhantomData<P>,
}

impl<P: Protocol, Q: Transport<Message>, const SHARED: bool, const B: usize> Default
    for Endpoint<P, Q, SHARED, B>
{
    fn default() -> Self {
        const {
            assert!(B == 1 || B == 2);
            assert!(
                !SHARED || B == 1 || matches!(P::RETIRE, Retirement::Tagged),
                "overlapping clients require wire tags"
            );
        }
        Self {
            buffers: [Buffer::Free; B],
            inbox: Q::default(),
            last: 0,
            first_held: 0,
            quarantine: None,
            protocol: core::marker::PhantomData,
        }
    }
}
impl<P: Protocol, Q: Transport<Message>, const SHARED: bool, const B: usize>
    Endpoint<P, Q, SHARED, B>
{
    /// A request number identifies a wait within this session. Zero on
    /// the wire is reserved for untagged replies.
    pub fn begin(&mut self, client: u8, ticks: u16) -> Result<u16, Error> {
        if client > u8::from(SHARED) || ticks == 0 {
            return Err(Error::Invalid);
        }
        if self.quarantine.is_some()
            || self
                .buffers
                .iter()
                .any(|b| matches!(b,Buffer::Waiting{client:c,..} if *c==client))
        {
            return Err(Error::Busy);
        }
        let slot = self
            .buffers
            .iter_mut()
            .find(|b| matches!(b, Buffer::Free))
            .ok_or(Error::Busy)?;
        self.last = self.last.checked_add(1).ok_or(Error::Exhausted)?;
        *slot = Buffer::Waiting {
            client,
            id: self.last,
            remaining: ticks,
        };
        Ok(self.last)
    }
    /// The first serialized terminal transition wins. A full mailbox holds
    /// the outcome in its original slot. No retry from the UART is required.
    fn finish(&mut self, i: usize, result: ResultKind) {
        let Buffer::Waiting { client, id, .. } = self.buffers[i] else {
            unreachable!()
        };
        match P::RETIRE {
            Retirement::Single if matches!(result, ResultKind::Data(_)) => {}
            Retirement::Single | Retirement::Drain => self.quarantine = Some(id),
            Retirement::Tagged => {}
        }
        let m = Message { client, id, result };
        self.buffers[i] = if self.inbox.push(m) {
            Buffer::Free
        } else {
            if !matches!(self.buffers[self.first_held], Buffer::Held(_)) {
                self.first_held = i
            }
            Buffer::Held(m)
        };
    }
    pub fn cancel(&mut self, client: u8, id: u16) -> bool {
        let Some(i) = self
            .buffers
            .iter()
            .position(|b| matches!(b,Buffer::Waiting{client:c,id:n,..} if *c==client&&*n==id))
        else {
            return false;
        };
        self.finish(i, ResultKind::Cancelled);
        true
    }
    pub fn tick(&mut self) {
        for i in 0..B {
            if let Buffer::Waiting { remaining, .. } = &mut self.buffers[i] {
                *remaining -= 1;
                if *remaining == 0 {
                    self.finish(i, ResultKind::Timeout)
                }
            }
        }
    }
    /// OneShot assumes exactly one terminal response per accepted request.
    /// A late terminal releases the quarantine without delivering its data.
    pub fn response(&mut self, wire_id: u16, value: u8) -> bool {
        let tagged = P::RETIRE == Retirement::Tagged;
        if tagged != (wire_id != 0) {
            return false;
        }
        if self.quarantine.is_some() {
            if P::RETIRE == Retirement::Single {
                self.quarantine = None
            }
            return false;
        }
        let Some(i) = self
            .buffers
            .iter()
            .position(|b| matches!(b,Buffer::Waiting{id,..} if !tagged||*id==wire_id))
        else {
            return false;
        };
        self.finish(i, ResultKind::Data(value));
        true
    }
    /// Only an ordered peer barrier after the producer stops and all old
    /// data has passed. An empty local RX FIFO cannot supply this evidence.
    pub fn barrier(&mut self, id: u16) -> bool {
        if P::RETIRE != Retirement::Drain || self.quarantine != Some(id) {
            return false;
        }
        self.quarantine = None;
        true
    }
    /// At most two slots can be held. Remember which filled first, even
    /// when two clients finish out of issue order.
    pub fn receive(&mut self) -> Option<Message> {
        let event = self.inbox.pop()?;
        let i = self.first_held;
        if let Buffer::Held(m) = self.buffers[i] {
            assert!(self.inbox.push(m));
            self.buffers[i] = Buffer::Free;
            self.first_held = (i + 1) % B;
        }
        Some(event)
    }
}

/// One task owns this retry slot. Do not dequeue again while staging refuses.
/// Corruption ends the attempt with a distinct error, never a data reply.
#[derive(Default)]
pub struct Delivery(Option<u32>);
impl Delivery {
    pub fn poll(
        &mut self,
        fetch: impl FnOnce() -> u32,
        app: &mut impl crate::interfaces::Sampler,
        pool: &mut impl crate::interfaces::Pool,
    ) -> Option<[u8; 4]> {
        use crate::interfaces::StageError;
        let word = self.0.take().unwrap_or_else(fetch);
        if word == 0 {
            return None;
        }
        let [kind, lo, hi, value] = word.to_le_bytes();
        if !matches!(kind, 16 | 17) {
            return Some(word.to_le_bytes());
        }
        match app.checked(pool, kind - 16, u16::from_le_bytes([lo, hi]), value) {
            Ok(v) => Some([kind, lo, hi, v]),
            Err(StageError::Refused) => {
                self.0 = Some(word);
                None
            }
            Err(StageError::Corrupt) => Some([0xfe, lo, hi, 0]),
        }
    }
}

/// Peer declarations describe the environment, not proof of physical shutdown.
/// Only the three protocol pairs below can be selected by the assembly entry.
pub struct CleanSession;
pub struct SingleTerminal;
pub struct OrderedBarrier;
mod peer {
    pub trait Sealed {}
    impl Sealed for super::CleanSession {}
    impl Sealed for super::SingleTerminal {}
    impl Sealed for super::OrderedBarrier {}
}
pub trait Compatible<W: Protocol>: peer::Sealed {}
impl Compatible<crate::transfer::Tagged> for CleanSession {}
impl Compatible<crate::transfer::OneShot> for SingleTerminal {}
impl Compatible<crate::transfer::Draining> for OrderedBarrier {}

impl<P: Protocol, Q: Transport<Message>, const SHARED: bool, const B: usize>
    Endpoint<P, Q, SHARED, B>
{
    pub fn connect<Peer: Compatible<P>>() -> Self {
        Self::default()
    }
}
