//! Bounded framing shared by the event and thread recipes.
#![no_std]
#![forbid(unsafe_code)]
pub mod protocol;
use protocol::decode;
use tt_modules::scheduler::{
    assembly::{Block, Create, Fifo, Handle, Wake},
    Multi, Ready, RoundRobin, State,
};

#[derive(Default)]
pub struct Input(tt_modules::services::FrameReceiver<8>);
impl Input {
    pub fn next(&mut self, read: impl FnMut() -> Option<u8>) -> Option<(u16, u32)> {
        self.0.receive(read, |frame| decode(*frame))
    }
}

// One permanently idle slot precedes the readers on every target.
pub const READERS: usize = 3;
pub const SLOTS: usize = {
    assert!(READERS > 0, "gateway needs a reader");
    READERS + 1
};

// Only workers enter the cooperative FIFO. Slot zero remains a real machine
// frame but needs neither a queue entry nor an idle priority level.
type Run = Multi<SLOTS, 1, false, RoundRobin, Fifo<SLOTS>, (), ()>;

/// A complete frame must be published before its reader becomes runnable.
pub trait FrameSink {
    fn push(&mut self, byte: u8) -> bool;
    fn publish(self);
}
pub struct Readers<B> {
    run: Run,
    wait: Fifo<SLOTS>,
    pending: [Option<B>; READERS],
}
impl<B> Default for Readers<B> {
    fn default() -> Self {
        Self {
            run: Run::with_storage((), RoundRobin, Default::default()),
            wait: Fifo::default(),
            pending: [const { None }; READERS],
        }
    }
}
impl<B: FrameSink> Readers<B> {
    pub fn current(&self) -> usize {
        self.run.current().unwrap_or(0)
    }
    pub fn start(&mut self) {
        // Permanent workers are never retired. Their first slot is also
        // the admission guard when START is repeated while all are blocked.
        if self.run.state(1) == Some(State::Vacant) {
            for id in 1..SLOTS {
                self.run.send(Create(id, 0)).unwrap();
            }
        }
    }
    pub fn block(&mut self, sink: B) {
        let id = self.current();
        assert!(id != 0);
        self.run.send(Block).unwrap();
        assert!(self.pending[id - 1].replace(sink).is_none());
        self.wait.push(0, id, |_, _, _| false);
    }
    pub fn drain(&mut self, mut read: impl FnMut() -> Option<u8>) {
        while let Some((_, id)) = self.wait.top() {
            let Some(b) = read() else { break };
            let slot = &mut self.pending[id - 1];
            if slot.as_mut().unwrap().push(b) {
                slot.take().unwrap().publish();
                self.wait.remove(0, id);
                debug_assert_eq!(self.run.state(id), Some(State::Blocked));
                self.run.send(Wake(id)).unwrap();
            }
        }
    }
}
