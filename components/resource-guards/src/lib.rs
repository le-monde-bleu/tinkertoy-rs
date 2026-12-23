//! Single owner for two task slots. A handle names one published incarnation.
//! Retiring the running task requires execution on the port's separate stack.
#![no_std]
#![forbid(unsafe_code)]
mod guards;
pub use guards::{CheckedBook, CheckedReady};
use tinkertoy_rs::{
    controller::{Controller, Failure},
    identity::{Requests, Ticket},
    memory::{Allocator, Block, Book, Constant},
    task::Attributes,
};

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Instance {
    slot: usize,
    token: Ticket,
}
impl Instance {
    pub fn slot(self) -> usize {
        self.slot
    }
}

pub struct Tasks<B> {
    inner: Controller<CheckedBook<B, 2>, Constant<8>, 2, 4, true>,
    issuer: Requests,
    handles: [Option<Instance>; 2],
}
impl<B: Book> Tasks<B> {
    pub fn new(book: B, limit: usize) -> Option<Self> {
        Some(Self {
            inner: Controller::new(Allocator::new(CheckedBook::new(book, limit, 8)), 2),
            issuer: Requests::new()?,
            handles: [None; 2],
        })
    }
    pub fn create(
        &mut self,
        size: usize,
        level: u8,
        init: impl FnOnce(&Block) -> Option<usize>,
    ) -> Result<Instance, Failure> {
        // Reserve identity before publication. Burn failed serials rather than reuse.
        let token = self.issuer.begin().ok_or(Failure::Full)?;
        self.issuer.cancel();
        let slot = self.inner.create(size, level, init)?;
        let instance = Instance { slot, token };
        self.handles[slot] = Some(instance);
        Ok(instance)
    }
    pub fn current(&self) -> Option<Instance> {
        self.handles[self.inner.current()?]
    }
    fn check(&self, h: Instance) -> Result<(), Failure> {
        if self.handles.get(h.slot) == Some(&Some(h)) {
            Ok(())
        } else {
            Err(Failure::NotFound)
        }
    }
    pub fn block(&mut self) -> Result<(), Failure> {
        self.inner.block()
    }
    pub fn wake(&mut self, h: Instance) -> Result<(), Failure> {
        self.check(h)?;
        self.inner.wake(h.slot)
    }
    pub fn kill(&mut self, h: Instance, finish: impl FnOnce(Attributes)) -> Result<(), Failure> {
        self.check(h)?;
        if self.current() == Some(h) {
            return Err(Failure::NotRunnable);
        }
        self.inner.kill_with(h.slot, finish)?;
        self.handles[h.slot] = None;
        Ok(())
    }
    /// Trusted trap adapter only. The saved frame must never be resumed.
    pub fn exit_on_kernel_stack(&mut self, finish: impl FnOnce(Attributes)) -> Result<(), Failure> {
        let h = self.current().ok_or(Failure::NotRunnable)?;
        self.inner.terminate_with(finish)?;
        self.handles[h.slot] = None;
        Ok(())
    }
}
