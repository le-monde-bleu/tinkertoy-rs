//! Scheduling adapters for the two execution models.
use crate::kernel::*;
use crate::task::{Dedicated, Task};

pub use crate::interfaces::Id;
impl Priority for Id {
    fn priority(&self) -> u8 {
        self.0
    }
}
pub type Sensor = Events<Highest, Preempt>;
pub type Valve = Events<Fifo, Cooperative>;
/// Idle is implicit. Suspended event frames nest on a single descending stack.
/// A cooperative queue never nests two non-idle handlers.
pub struct Events<P, H, const MAX: u8 = 3, const DEPTH: usize = 4, const WAIT: usize = 3> {
    pending: Kernel<Id, P, Preempt, WAIT>,
    strategy: core::marker::PhantomData<H>,
    active: [Id; DEPTH],
    chain: crate::stacks::Chain<DEPTH>,
}
impl<P: Policy<Id>, H: OnCreate<Id, P>, const M: u8, const D: usize, const W: usize>
    Events<P, H, M, D, W>
{
    pub const fn new() -> Self {
        Self {
            pending: Kernel::new(),
            strategy: core::marker::PhantomData,
            active: [Id(0); D],
            chain: crate::stacks::Chain::empty(),
        }
    }
    pub fn busy(&self, id: Id) -> bool {
        self.active[..self.chain.depth()].contains(&id) || self.pending.contains(&id)
    }
    pub fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        if self.chain.depth() == D || id.0 == 0 || id.0 > M {
            return Err(id);
        }
        if self.chain.depth() > 0 && !H::preempt(&id, &self.active[self.chain.depth() - 1]) {
            self.pending.post(id)?;
            return Ok(None);
        }
        self.active[self.chain.depth()] = id;
        assert!(self.chain.push(sp));
        Ok(Some(id))
    }
    /// Complete a handler. A queued sibling reuses its stack space.
    pub fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        if self.chain.depth() == 0 {
            return None;
        }
        let parent = self.chain.pop()?;
        if let Some(&id) = self.pending.current() {
            if self.chain.depth() == 0 || H::preempt(&id, &self.active[self.chain.depth() - 1]) {
                self.pending.leave();
                self.active[self.chain.depth()] = id;
                assert!(self.chain.push(parent));
                return Some((parent, Some(id)));
            }
        }
        Some((parent, None))
    }
}
impl<P: Policy<Id>, H: OnCreate<Id, P>, const M: u8, const D: usize, const W: usize> Default
    for Events<P, H, M, D, W>
{
    fn default() -> Self {
        Self::new()
    }
}

#[derive(Default)]
pub struct Receive {
    pub addr: usize,
    pub done: usize,
    pub size: usize,
}
pub type Thread = Task<Dedicated, (), Receive>;
type Threads = Kernel<usize, Fifo, Cooperative, 2>;
#[derive(Debug, PartialEq, Eq)]
pub enum ReceiveError {
    Idle,
    WrongBuffer,
}
pub struct Workers {
    threads: [Thread; 4],
    run: Threads,
    wait: Threads,
}
impl Workers {
    pub fn new(threads: [Thread; 4]) -> Self {
        let mut run = Threads::new();
        for id in 1..=3 {
            run.post(id).unwrap()
        }
        Self {
            threads,
            run,
            wait: Threads::new(),
        }
    }
    pub fn completion(&self, id: usize) -> Option<(usize, usize)> {
        let t = self.threads.get(id)?;
        (t.io.done > 0 && t.io.done == t.io.size).then_some((t.stack.sp, t.io.done))
    }
    pub fn current_sp(&self) -> usize {
        self.threads[self.current()].stack.sp
    }
    pub fn save_current(&mut self, sp: usize) {
        self.threads[self.current()].stack.sp = sp;
    }
    pub fn progress(&self, id: usize) -> Option<usize> {
        self.threads.get(id).map(|t| t.io.done)
    }
    pub fn current(&self) -> usize {
        self.run.current().copied().unwrap_or(0)
    }
    // Avoid nesting an extra service frame above the queue operations on MSP.
    #[inline(always)]
    pub fn block(&mut self, addr: usize, size: usize) -> Option<usize> {
        if size == 0 || addr.checked_add(size).is_none() {
            return None;
        }
        let id = self.run.leave()?;
        self.threads[id].io = Receive {
            addr,
            size,
            done: 0,
        };
        self.wait.post(id).unwrap();
        Some(id)
    }
    pub fn pending(&self) -> bool {
        self.wait.current().is_some()
    }
    /// ID and registered destination of the blocked task at the head.
    pub fn destination(&self) -> Option<(usize, usize, usize)> {
        let id = *self.wait.current()?;
        let io = &self.threads[id].io;
        Some((id, io.addr, io.size))
    }
    /// Accept only the exact buffer registered by the head waiter.
    /// A mismatched slice never consumes a byte or advances the queue.
    pub fn drain_into(
        &mut self,
        buf: &mut [core::mem::MaybeUninit<u8>],
        read: impl FnMut() -> Option<u8>,
    ) -> Result<Option<usize>, ReceiveError> {
        self.receiver()
            .ok_or(ReceiveError::Idle)?
            .drain_into(buf, read)
    }
    /// A pending receiver exclusively borrows the task and queue state.
    /// ```compile_fail,E0499
    /// use tinkertoy_rs::runtime::Workers;
    /// fn wrong(w:&mut Workers){
    ///     let rx=w.receiver().unwrap();
    ///     w.save_current(4096);
    ///     let _=rx.destination();
    /// }
    /// ```
    #[inline]
    pub fn receiver(&mut self) -> Option<Receiver<'_>> {
        let id = *self.wait.current()?;
        Some(Receiver { workers: self, id })
    }
    fn finish_receive(&mut self, id: usize) {
        self.wait.leave();
        self.run.post(id).unwrap();
    }
    /// The caller supplies the only operation that accesses task memory.
    pub fn byte(&mut self, value: u8, store: impl FnOnce(usize, u8)) -> Option<usize> {
        let id = *self.wait.current()?;
        let io = &mut self.threads[id].io;
        store(io.addr + io.done, value);
        io.done += 1;
        if io.done < io.size {
            return None;
        }
        self.finish_receive(id);
        Some(id)
    }
}

/// Exclusive, single-use view of the current waiter. No borrow survives an IRQ.
pub struct Receiver<'a> {
    workers: &'a mut Workers,
    id: usize,
}
impl Receiver<'_> {
    pub fn remaining(&self) -> usize {
        let io = &self.workers.threads[self.id].io;
        io.size - io.done
    }
    #[inline]
    pub fn destination(&self) -> (usize, usize, usize, usize) {
        let t = &self.workers.threads[self.id];
        (self.id, t.stack.sp, t.io.addr, t.io.size)
    }
    #[inline]
    pub fn drain_into(
        self,
        buf: &mut [core::mem::MaybeUninit<u8>],
        mut read: impl FnMut() -> Option<u8>,
    ) -> Result<Option<usize>, ReceiveError> {
        let id = self.id;
        let io = &mut self.workers.threads[id].io;
        if buf.as_ptr() as usize != io.addr || buf.len() != io.size || io.done >= io.size {
            return Err(ReceiveError::WrongBuffer);
        }
        for slot in &mut buf[io.done..] {
            let Some(byte) = read() else { return Ok(None) };
            slot.write(byte);
            io.done += 1;
        }
        self.workers.finish_receive(id);
        Ok(Some(id))
    }
}

impl<P: Policy<Id>, H: OnCreate<Id, P>> crate::interfaces::modules::Scheduler<4> for Events<P, H> {
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        Events::post(self, id, sp)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        Events::complete(self)
    }
    fn busy(&self, id: Id) -> bool {
        Events::busy(self, id)
    }
}
