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

/// The controller counts bytes. The sink cannot advance the wake boundary.
pub trait Sink<const N: usize> {
    const EMPTY: Self;
    fn write(&mut self, offset: usize, b: u8);
    fn publish(&mut self);
}
impl Sink<32> for [u8; 32] {
    const EMPTY: Self = [0; 32];
    fn write(&mut self, i: usize, b: u8) {
        self[i] = b
    }
    fn publish(&mut self) {}
}
impl<D, const N: usize> Sink<N> for Option<tt_modules::services::pool::Writer<'_, D, N>> {
    const EMPTY: Self = None;
    fn write(&mut self, _: usize, b: u8) {
        assert!(self.as_mut().unwrap().push(b))
    }
    fn publish(&mut self) {
        assert!(self.take().unwrap().publish().is_ok())
    }
}
pub type Readers = ReaderSet<[u8; 32]>;
pub struct ReaderSet<B> {
    run: Run,
    wait: Fifo<SLOTS>,
    data: [B; READERS],
    filled: [u8; READERS],
}
impl<B: Sink<32>> Default for ReaderSet<B> {
    fn default() -> Self {
        let run = Run::with_storage((), RoundRobin, Default::default());
        Self {
            run,
            wait: Fifo::default(),
            data: [const { B::EMPTY }; READERS],
            filled: [0; READERS],
        }
    }
}
impl<B: Sink<32>> ReaderSet<B> {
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
    pub fn wait_for(&mut self, sink: B) {
        self.enqueue(Some(sink))
    }
    fn enqueue(&mut self, sink: Option<B>) {
        let id = self.current();
        assert!(id != 0);
        self.run.send(Block).unwrap();
        if let Some(sink) = sink {
            self.data[id - 1] = sink;
        }
        self.filled[id - 1] = 0;
        self.wait.push(0, id, |_, _, _| false);
    }
    pub fn drain(&mut self, mut read: impl FnMut() -> Option<u8>) {
        while let Some((_, id)) = self.wait.top() {
            let Some(b) = read() else { break };
            let n = &mut self.filled[id - 1];
            self.data[id - 1].write(usize::from(*n), b);
            *n += 1;
            if *n == 32 {
                self.data[id - 1].publish();
                self.wait.remove(0, id);
                debug_assert_eq!(self.run.state(id), Some(State::Blocked));
                self.run.send(Wake(id)).unwrap();
            }
        }
    }
}
impl Readers {
    pub fn block(&mut self) {
        self.enqueue(None)
    }
    pub fn word(&self, id: usize, index: u32) -> Option<u32> {
        if id == 0 || id != self.current() || index >= 8 || self.filled[id - 1] != 32 {
            return None;
        }
        let start = index as usize * 4;
        Some(u32::from_le_bytes(
            self.data[id - 1][start..start + 4].try_into().unwrap(),
        ))
    }
}
