//! Static thread descriptions and bounded, shared-stack events.
//! Only the machine retains suspended frames.
use crate::scheduler::assembly::{Create, Handle, Schedule};
use crate::scheduler::Error as ScheduleError;

#[derive(Clone, Copy)]
pub struct Thread<F> {
    pub entry: F,
    pub stack: usize,
    pub priority: u8,
    pub ready: bool,
}

/// Derive the machine geometry from the same list used for startup. The
/// foundation's Layout remains the sole authority on permitted stack sizes.
pub const fn stacks<F: Copy, const N: usize, const L: usize>(tasks: &[Thread<F>; N]) -> [usize; N] {
    assert!(N > 0 && tasks[0].ready, "missing boot task");
    let mut sizes = [0; N];
    let mut i = 0;
    while i < N {
        assert!((tasks[i].priority as usize) < L, "invalid initial priority");
        sizes[i] = tasks[i].stack;
        i += 1;
    }
    sizes
}
/// Consume a fresh scheduler. Failure cannot publish a partially built set.
pub fn start<const L: usize, const P: bool, const N: usize, F, S>(
    tasks: &[Thread<F>; N],
    mut scheduler: S,
) -> Result<S, ScheduleError>
where
    S: Schedule<N, L, P> + Handle<Create>,
{
    if N == 0 || !tasks[0].ready || scheduler.current().is_some() {
        return Err(ScheduleError::WrongState);
    }
    for (i, t) in tasks.iter().enumerate() {
        if scheduler.state(i) != Some(crate::task::State::Vacant) {
            return Err(ScheduleError::WrongState);
        }
        if usize::from(t.priority) >= L {
            return Err(ScheduleError::InvalidLevel);
        }
        if t.ready {
            scheduler.send(Create(i, t.priority.into()))?;
        }
    }
    if scheduler.current() != Some(0) {
        return Err(ScheduleError::WrongState);
    }
    Ok(scheduler)
}

/// Only a dedicated thread port should supply this capability.
pub trait Suspend {
    fn block(&mut self);
}

pub type Handler = extern "C" fn() -> !;
#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Invalid,
    Missing,
    Busy,
    Depth,
    Full,
    Idle,
}

/// ID zero is idle. Removal must never invalidate a queued activation.
pub trait Bindings {
    fn lookup(&self, id: usize) -> Option<Handler>;
    fn bind(&mut self, id: usize, entry: Option<Handler>) -> Result<(), Error>;
}
pub struct Registry<const N: usize>(pub [Option<Handler>; N]);
impl<const N: usize> Bindings for Registry<N> {
    fn lookup(&self, id: usize) -> Option<Handler> {
        self.0.get(id).copied().flatten()
    }
    fn bind(&mut self, id: usize, entry: Option<Handler>) -> Result<(), Error> {
        if id == 0 {
            return Err(Error::Invalid);
        }
        let slot = self.0.get_mut(id).ok_or(Error::Invalid)?;
        if entry.is_none() && slot.is_none() {
            return Err(Error::Missing);
        }
        *slot = entry;
        Ok(())
    }
}

/// PREEMPT nests higher IDs and keeps stable priority order. Otherwise FIFO.
/// Pending IDs resolve the binding when they start, never mid-invocation.
pub struct Events<R, const D: usize, const W: usize, const PREEMPT: bool> {
    registry: R,
    active: [usize; D],
    pending: [usize; W],
    depth: usize,
    len: usize,
}
impl<R: Bindings, const D: usize, const W: usize, const P: bool> Events<R, D, W, P> {
    pub const fn new(registry: R) -> Self {
        const { assert!(D > 0) }
        Self {
            registry,
            active: [0; D],
            pending: [0; W],
            depth: 0,
            len: 0,
        }
    }
    /// Deliver once per period, skipping missed activations while busy.
    pub fn periodic<const PERIOD: u16>(
        &mut self,
        ticks: &mut u16,
        id: usize,
    ) -> Result<Option<Handler>, Error> {
        const {
            assert!(PERIOD > 0);
        }
        *ticks = ticks.wrapping_add(1);
        if *ticks == PERIOD {
            *ticks = 0;
            if self.current() == 0 {
                return self.post(id);
            }
        }
        Ok(None)
    }
    pub fn current(&self) -> usize {
        self.active[..self.depth].last().copied().unwrap_or(0)
    }
    pub fn bind(&mut self, id: usize, h: Option<Handler>) -> Result<(), Error> {
        if id == 0 {
            return Err(Error::Invalid);
        }
        if h.is_none()
            && (self.active[..self.depth].contains(&id) || self.pending[..self.len].contains(&id))
        {
            return Err(Error::Busy);
        }
        self.registry.bind(id, h)
    }
    fn enters(&self, id: usize) -> bool {
        self.depth == 0 || P && id > self.current()
    }
    pub fn post(&mut self, id: usize) -> Result<Option<Handler>, Error> {
        if id == 0 {
            return Err(Error::Invalid);
        }
        let h = self.registry.lookup(id).ok_or(Error::Missing)?;
        if self.enters(id) {
            if self.depth == D {
                return Err(Error::Depth);
            }
            self.active[self.depth] = id;
            self.depth += 1;
            return Ok(Some(h));
        }
        if self.len == W {
            return Err(Error::Full);
        }
        let pos = if P {
            self.pending[..self.len].partition_point(|&k| k >= id)
        } else {
            self.len
        };
        // Shift towards the free slot first. Small inline queues avoid a
        // general-purpose memmove and its range-error formatting paths.
        for i in (pos..self.len).rev() {
            self.pending[i + 1] = self.pending[i];
        }
        self.pending[pos] = id;
        self.len += 1;
        Ok(None)
    }
    /// A sibling reuses the outgoing frame's space. Otherwise resume the parent.
    pub fn complete(&mut self) -> Result<Option<Handler>, Error> {
        if self.depth == 0 {
            return Err(Error::Idle);
        }
        self.depth -= 1;
        if self.len != 0 && self.enters(self.pending[0]) {
            let id = self.pending[0];
            let Some(h) = self.registry.lookup(id) else {
                self.depth += 1;
                return Err(Error::Missing);
            };
            for i in 1..self.len {
                self.pending[i - 1] = self.pending[i];
            }
            self.len -= 1;
            self.active[self.depth] = id;
            self.depth += 1;
            return Ok(Some(h));
        }
        Ok(None)
    }
}
