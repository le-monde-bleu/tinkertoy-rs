//! Fixed-frame requests. Slot zero is idle, slots 1..=R are permanent readers.
//! Readiness and receive order are independent. Only a full frame permits wakeup.
use super::pool::{Pool, Writer};
use crate::dispatcher::{Decision, Request};
use crate::scheduler::{
    assembly::{Block, Create, Handle, Schedule, Wake},
    Fits, State,
};

/// The controller counts bytes. The sink cannot advance the wake boundary.
pub trait Sink<const N: usize> {
    const EMPTY: Self;
    fn write(&mut self, offset: usize, b: u8);
    fn publish(&mut self);
}
impl<const N: usize> Sink<N> for [u8; N] {
    const EMPTY: Self = [0; N];
    fn write(&mut self, i: usize, b: u8) {
        self[i] = b
    }
    fn publish(&mut self) {}
}
impl<D, const N: usize> Sink<N> for Option<Writer<'_, D, N>> {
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
pub struct Requests<B, S, Q, const L: usize, const R: usize, const N: usize> {
    run: S,
    wait: Q,
    data: [B; R],
    filled: [u8; R],
}
impl<const L: usize, const R: usize, const N: usize, B: Sink<N>, S, Q: Fits<L, 1>>
    Requests<B, S, Q, L, R, N>
where
    S: Schedule<L, 1, false> + Handle<Create> + Handle<Block> + Handle<Wake>,
{
    pub fn new(run: S, wait: Q) -> Self {
        const {
            assert!(R > 0 && L == R + 1 && N > 0 && N <= u8::MAX as usize);
        }
        assert!(wait.top().is_none());
        Self {
            run,
            wait,
            data: [const { B::EMPTY }; R],
            filled: [0; R],
        }
    }

    pub fn current(&self) -> usize {
        self.run.current().unwrap_or(0)
    }
    pub fn start(&mut self) {
        // Permanent workers are never retired. Their first slot is also
        // the admission guard when START is repeated while all are blocked.
        if self.run.state(1) == Some(State::Vacant) {
            for id in 1..L {
                self.run.send(Create(id, 0)).unwrap();
            }
        }
    }
    pub fn start_service(&mut self, r: Request) -> Decision {
        if r.caller != 0 || r.value != 0 {
            return r.deny();
        }
        self.start();
        r.resume(self.current(), 0)
    }
    pub fn slot_service(&mut self, r: Request) -> Decision {
        if r.value != 0 || !(1..L).contains(&r.caller) {
            return r.deny();
        }
        r.resume(r.caller, (r.caller - 1) as u32)
    }
    /// Pool shape is checked by the type. Only the current reader may request its slot.
    pub fn grant_service<'a, D: 'a>(&mut self, r: Request, pool: &'a Pool<D, R, N>) -> Decision
    where
        B: From<Writer<'a, D, N>>,
    {
        if r.caller == 0 || r.caller != self.current() {
            return r.deny();
        }
        let Some(writer) = pool.grant(r.caller - 1, r.value) else {
            return r.deny();
        };
        self.wait_for(writer.into());
        r.resume(self.current(), 0)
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
    pub fn pump(&mut self, read: &mut dyn FnMut() -> Option<u8>) -> usize {
        self.drain(read);
        self.current()
    }
    pub fn drain(&mut self, mut read: impl FnMut() -> Option<u8>) {
        while let Some((_, id)) = self.wait.top() {
            // An invalid/stale queue head must not consume a UART byte.
            if !(1..L).contains(&id) || self.run.state(id) != Some(State::Blocked) {
                return;
            }
            let n = &mut self.filled[id - 1];
            let sink = &mut self.data[id - 1];
            while usize::from(*n) < N {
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
impl<const L: usize, const R: usize, const N: usize, S, Q: Fits<L, 1>>
    Requests<[u8; N], S, Q, L, R, N>
where
    S: Schedule<L, 1, false> + Handle<Create> + Handle<Block> + Handle<Wake>,
{
    pub fn block_service(&mut self, r: Request) -> Decision {
        if r.caller == 0 || r.value != 0 || r.caller != self.current() {
            return r.deny();
        }
        self.block();
        r.resume(self.current(), 0)
    }
    pub fn word_service(&mut self, r: Request) -> Decision {
        r.resume(r.caller, self.word(r.caller, r.value).unwrap_or(u32::MAX))
    }
    pub fn block(&mut self) {
        self.enqueue(None)
    }
    pub fn word(&self, id: usize, index: u32) -> Option<u32> {
        const {
            assert!(N % 4 == 0);
        }
        if id == 0
            || id != self.current()
            || index >= (N / 4) as u32
            || usize::from(self.filled[id - 1]) != N
        {
            return None;
        }
        let start = index as usize * 4;
        Some(u32::from_le_bytes(
            self.data[id - 1][start..start + 4].try_into().unwrap(),
        ))
    }
}
