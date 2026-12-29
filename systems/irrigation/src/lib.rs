//! Bounded framing shared by the event and thread recipes.
#![no_std]
#![forbid(unsafe_code)]
use irrigation_protocol::decode;
use tt_modules::scheduler::{
    assembly::{Block, Create, Fifo, Handle, Wake, Yield},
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

/// N30 Workers with permanent private frame buffers. No pointer or saved SP.
pub struct Readers {
    run: Multi<SLOTS, 2, false, RoundRobin, tt_modules::scheduler::Linked<SLOTS, 2>, usize, ()>,
    wait: Fifo<SLOTS>,
    data: [[u8; 32]; READERS],
    filled: [usize; READERS],
}
impl Default for Readers {
    fn default() -> Self {
        let mut run = Multi::with_storage((), RoundRobin, Default::default());
        for id in 0..SLOTS {
            run.send(Create(id, usize::from(id != 0))).unwrap();
        }
        Self {
            run,
            wait: Fifo::default(),
            data: [[0; 32]; READERS],
            filled: [0; READERS],
        }
    }
}
impl Readers {
    pub fn current(&self) -> usize {
        self.run.current().unwrap()
    }
    pub fn start(&mut self) {
        self.run.send(Yield).unwrap();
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
            self.data[id - 1][*n] = b;
            *n += 1;
            if *n == 32 {
                self.wait.remove(0, id);
                debug_assert_eq!(self.run.state(id), Some(State::Blocked));
                self.run.send(Wake(id)).unwrap();
                if self.current() == 0 {
                    self.run.send(Yield).unwrap();
                }
            }
        }
    }
}
