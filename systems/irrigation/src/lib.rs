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
pub struct Input {
    buf: [u8; 8],
    pos: usize,
}
impl Input {
    pub fn next(&mut self, mut read: impl FnMut() -> Option<u8>) -> Option<(u16, u32)> {
        while let Some(b) = read() {
            self.buf[self.pos] = b;
            self.pos += 1;
            if self.pos == 8 {
                self.pos = 0;
                if let Some(m) = decode(self.buf) {
                    return Some(m);
                }
            }
        }
        None
    }
}

// One permanently idle slot precedes the readers on every target.
const READERS: usize = 3;
pub const SLOTS: usize = {
    assert!(READERS > 0, "gateway needs a reader");
    READERS + 1
};

// Only workers enter the cooperative FIFO. Slot zero remains a real machine
// frame but needs neither a queue entry nor an idle priority level.
type Run = Multi<SLOTS, 1, false, RoundRobin, Fifo<SLOTS>, (), ()>;

/// Each permanent reader owns one private frame. Only complete words cross the ABI.
pub struct Readers {
    run: Run,
    wait: Fifo<SLOTS>,
    data: [[u8; 32]; READERS],
    filled: [u8; READERS],
}
impl Default for Readers {
    fn default() -> Self {
        let run = Run::with_storage((), RoundRobin, Default::default());
        Self {
            run,
            wait: Fifo::default(),
            // Fold the nested array before codegen, avoiding a temporary on MSP.
            data: const { [[0; 32]; READERS] },
            filled: [0; READERS],
        }
    }
}
impl Readers {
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
    pub fn block(&mut self) {
        let id = self.current();
        assert!(id != 0);
        self.run.send(Block).unwrap();
        self.filled[id - 1] = 0;
        self.wait.push(0, id, |_, _, _| false);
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
    pub fn drain(&mut self, mut read: impl FnMut() -> Option<u8>) {
        while let Some((_, id)) = self.wait.top() {
            let Some(b) = read() else { break };
            let n = &mut self.filled[id - 1];
            self.data[id - 1][usize::from(*n)] = b;
            *n += 1;
            if *n == 32 {
                self.wait.remove(0, id);
                debug_assert_eq!(self.run.state(id), Some(State::Blocked));
                self.run.send(Wake(id)).unwrap();
            }
        }
    }
}
