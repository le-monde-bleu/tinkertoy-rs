//! Scheduling adapters for the two execution models.
use crate::kernel::*;
use crate::task::{Dedicated, Task};

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Id(pub u8);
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
    parents: [usize; DEPTH],
    depth: usize,
}
impl<P: Policy<Id>, H: OnCreate<Id, P>, const M: u8, const D: usize, const W: usize>
    Events<P, H, M, D, W>
{
    pub const fn new() -> Self {
        Self {
            pending: Kernel::new(),
            strategy: core::marker::PhantomData,
            active: [Id(0); D],
            parents: [0; D],
            depth: 0,
        }
    }
    pub fn busy(&self, id: Id) -> bool {
        self.active[..self.depth].contains(&id) || self.pending.contains(&id)
    }
    pub fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        if self.depth == D || id.0 == 0 || id.0 > M {
            return Err(id);
        }
        if self.depth > 0 && !H::preempt(&id, &self.active[self.depth - 1]) {
            self.pending.post(id)?;
            return Ok(None);
        }
        self.active[self.depth] = id;
        self.parents[self.depth] = sp;
        self.depth += 1;
        Ok(Some(id))
    }
    /// Complete a handler. A queued sibling reuses its stack space.
    pub fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        if self.depth == 0 {
            return None;
        }
        self.depth -= 1;
        let parent = self.parents[self.depth];
        if let Some(&id) = self.pending.current() {
            if self.depth == 0 || H::preempt(&id, &self.active[self.depth - 1]) {
                self.pending.leave();
                self.active[self.depth] = id;
                self.depth += 1;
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
pub struct Workers {
    pub threads: [Thread; 4],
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
    pub fn current(&self) -> usize {
        self.run.current().copied().unwrap_or(0)
    }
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
    /// The caller supplies the only operation that accesses task memory.
    pub fn byte(&mut self, value: u8, store: impl FnOnce(usize, u8)) -> Option<usize> {
        let id = *self.wait.current()?;
        let io = &mut self.threads[id].io;
        store(io.addr + io.done, value);
        io.done += 1;
        if io.done < io.size {
            return None;
        }
        self.wait.leave();
        self.run.post(id).unwrap();
        Some(id)
    }
}
