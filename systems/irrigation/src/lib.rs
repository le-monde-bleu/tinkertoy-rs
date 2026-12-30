//! Bounded framing shared by the event and thread recipes.
#![no_std]
#![forbid(unsafe_code)]
pub mod protocol;
use protocol::decode;
pub mod threads;
pub use threads::{ReaderSet, Readers};
use tt_modules::scheduler::{
    assembly::{Block, Create, Handle, Schedule, Wake},
    Fits, State,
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
/// Only the scheduler handles runnable slots. The receive FIFO must be empty
/// at boot and remove exactly its head, preserving reader arrival order.
pub struct Controller<B, S, Q> {
    run: S,
    wait: Q,
    data: [B; READERS],
    filled: [u8; READERS],
}
impl<B: Sink<32>, S, Q: Fits<SLOTS, 1>> Controller<B, S, Q>
where
    S: Schedule<SLOTS, 1, false> + Handle<Create> + Handle<Block> + Handle<Wake>,
{
    pub fn new(run: S, wait: Q) -> Self {
        assert!(wait.top().is_none());
        Self {
            run,
            wait,
            data: [const { B::EMPTY }; READERS],
            filled: [0; READERS],
        }
    }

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
            // An invalid/stale queue head must not consume a UART byte.
            if !(1..SLOTS).contains(&id) || self.run.state(id) != Some(State::Blocked) {
                return;
            }
            let n = &mut self.filled[id - 1];
            let sink = &mut self.data[id - 1];
            while *n < 32 {
                let Some(b) = read() else { return };
                sink.write(usize::from(*n), b);
                *n += 1;
            }
            sink.publish();
            self.wait.remove(0, id);
            self.run.send(Wake(id)).unwrap();
        }
    }
}
impl<S, Q: Fits<SLOTS, 1>> Controller<[u8; 32], S, Q>
where
    S: Schedule<SLOTS, 1, false> + Handle<Create> + Handle<Block> + Handle<Wake>,
{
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
