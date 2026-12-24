//! Single-controller stack instances. Only the port can establish that
//! execution has reached its interrupt stack. All offsets are arena-relative.
use core::sync::atomic::{AtomicUsize, Ordering};
static DOMAINS: AtomicUsize = AtomicUsize::new(0);
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Instance {
    domain: usize,
    id: usize,
    generation: u32,
}
impl Instance {
    pub fn task(self) -> usize {
        self.id
    }
}
#[derive(Debug)]
pub struct Writeback {
    owner: Instance,
    serial: u32,
}
#[derive(Clone, Copy)]
struct Record {
    start: usize,
    end: usize,
    generation: u32,
    pending: u32,
}
impl Record {
    const EMPTY: Self = Self {
        start: 0,
        end: 0,
        generation: 0,
        pending: 0,
    };
}

/// Never reset the sequence while a client can still hold an old key.
pub struct Stacks<const N: usize, const LIMIT: u32 = { u32::MAX }> {
    domain: usize,
    records: [Record; N],
    sequence: u32,
    active: usize,
    suspended: [bool; N],
}
impl<const N: usize, const LIMIT: u32> Stacks<N, LIMIT> {
    pub const fn empty() -> Self {
        Self {
            domain: 0,
            records: [Record::EMPTY; N],
            sequence: 0,
            active: N,
            suspended: [false; N],
        }
    }
    fn serial(&mut self) -> Option<u32> {
        if self.sequence == LIMIT {
            return None;
        }
        self.sequence += 1;
        Some(self.sequence)
    }
    pub fn instance(&self, id: usize) -> Option<Instance> {
        let generation = self.records.get(id)?.generation;
        (generation != 0).then_some(Instance {
            domain: self.domain,
            id,
            generation,
        })
    }
    pub fn bind(&mut self, id: usize, start: usize, size: usize) -> Option<Instance> {
        let end = start.checked_add(size)?;
        if size == 0
            || self.records.get(id)?.generation != 0
            || self
                .records
                .iter()
                .any(|r| r.generation != 0 && start < r.end && r.start < end)
        {
            return None;
        }
        if self.domain == 0 {
            self.domain = DOMAINS
                .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |v| v.checked_add(1))
                .ok()?
                + 1;
        }
        let generation = self.serial()?;
        self.records[id] = Record {
            start,
            end,
            generation,
            pending: 0,
        };
        Some(Instance {
            domain: self.domain,
            id,
            generation,
        })
    }
    pub fn valid(&self, k: Instance) -> bool {
        self.instance(k.id) == Some(k)
    }
    pub fn ready(&self, k: Instance) -> bool {
        self.valid(k) && self.active != k.id && self.records[k.id].pending == 0
    }
    // Only committed service transitions change eligibility. A policy's
    // report that a blocked task is Running does not make it resumable.
    pub fn suspend(&mut self, k: Instance, blocked: bool) -> bool {
        if !self.ready(k) {
            return false;
        }
        self.suspended[k.id] = blocked;
        true
    }
    pub fn enter(&mut self, k: Instance, sp: usize) -> bool {
        if self.active != N || !self.ready(k) || self.suspended[k.id] {
            return false;
        }
        let r = &self.records[k.id];
        if !(r.start..r.end).contains(&sp) {
            return false;
        }
        self.active = k.id;
        true
    }
    /// Only after the trap has left the task stack and the port saved its SP.
    pub fn detach(&mut self, k: Instance, sp: usize) -> bool {
        if !self.valid(k) || (self.active != N && self.active != k.id) {
            return false;
        }
        let r = &self.records[k.id];
        if !(r.start..r.end).contains(&sp) {
            return false;
        }
        self.active = N;
        true
    }
    pub fn hold(&mut self, k: Instance) -> Option<Writeback> {
        if !self.ready(k) {
            return None;
        }
        let serial = self.serial()?;
        self.records[k.id].pending = serial;
        Some(Writeback { owner: k, serial })
    }
    /// A borrowed ticket may be replayed. Matching both serials prevents ABA.
    pub fn complete(&mut self, w: &Writeback, store: impl FnOnce(usize)) -> bool {
        let k = w.owner;
        if !self.valid(k) || self.records[k.id].pending != w.serial {
            return false;
        }
        store(k.id);
        self.records[k.id].pending = 0;
        true
    }
    pub fn retire(&mut self, k: Instance) -> bool {
        if !self.ready(k) {
            return false;
        }
        self.suspended[k.id] = false;
        self.records[k.id] = Record::EMPTY;
        true
    }
}
/// A permanent shared stack has no independent reclamation of child regions.
/// A sibling can only reuse the top position after the previous child popped.
pub struct Chain<const D: usize> {
    parents: [usize; D],
    depth: usize,
}
impl<const D: usize> Chain<D> {
    pub const fn empty() -> Self {
        Self {
            parents: [0; D],
            depth: 0,
        }
    }
    pub fn depth(&self) -> usize {
        self.depth
    }
    pub fn push(&mut self, parent: usize) -> bool {
        if self.depth == D {
            return false;
        }
        self.parents[self.depth] = parent;
        self.depth += 1;
        true
    }
    pub fn pop(&mut self) -> Option<usize> {
        self.depth = self.depth.checked_sub(1)?;
        Some(self.parents[self.depth])
    }
}
