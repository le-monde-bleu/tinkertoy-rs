//! Serialized sampler profile. Backends own their state and preserve the
//! documented transitions. Trait conformance alone cannot certify behavior.
use crate::{
    controller::Controller,
    events::{RegisterError, Registry},
    memory::{Allocator, Constant, FreeList},
    request::Queue,
    runtime::Id,
    scheduler::{assembly::*, Multi},
    transfer::{Channel, Draining, Loan, Notice, Phase, Protocol, Refusal, Stopped, Transport},
};

/// Two tasks, preemptive, priorities 1 and 3. No timer or priority changes required.
pub trait Scheduler:
    Schedule<2, 4, true>
    + Handle<Create>
    + Handle<Block>
    + Handle<Wake>
    + Handle<Kill>
    + Handle<Terminate>
{
    fn empty() -> Self;
}
impl Scheduler for Multi<2, 4, true> {
    fn empty() -> Self {
        Self::new(2)
    }
}

/// Boot runs task 1. Blocking it runs task 0, wake preempts task 0.
/// Restart replaces the running worker, preserving task 0.
pub trait Tasks {
    fn boot() -> Self;
    fn suspend(&mut self);
    fn resume(&mut self);
    fn replace(&mut self);
    fn running(&self) -> usize;
}
pub type Dynamic<S = Multi<2, 4, true>> = Controller<FreeList<2>, Constant<8>, 2, 4, true, S>;
impl<S: Scheduler> Tasks for Dynamic<S> {
    fn boot() -> Self {
        let mut tasks = Self::assemble(Allocator::new(FreeList::<2>::new(128)), S::empty());
        assert!(matches!(tasks.create(64, 1, |b| Some(b.offset())), Ok(0)));
        assert!(matches!(tasks.create(64, 3, |b| Some(b.offset())), Ok(1)));
        tasks
    }
    fn suspend(&mut self) {
        assert!(self.block().is_ok())
    }
    fn resume(&mut self) {
        assert!(self.wake(1).is_ok())
    }
    fn replace(&mut self) {
        assert!(self.kill(1).is_ok());
        assert!(matches!(self.create(64, 3, |b| Some(b.offset())), Ok(1)));
    }
    fn running(&self) -> usize {
        self.current().unwrap()
    }
}

/// Nonzero handlers for IDs 1 and 2. Entry zero is reserved.
pub trait Bindings {
    fn empty() -> Self;
    fn get(&self, id: Id) -> Option<usize>;
    fn bind(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>;
    fn remove(&mut self, id: Id) -> Result<(), RegisterError>;
}
impl Bindings for Registry<3> {
    fn empty() -> Self {
        Self::new([1, 0, 0])
    }
    fn get(&self, id: Id) -> Option<usize> {
        self.lookup(id)
    }
    fn bind(&mut self, id: Id, e: usize) -> Result<(), RegisterError> {
        self.register(id, e)
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        self.clear_idle_checked(id)
    }
}

pub use crate::interfaces::Pool;
#[derive(Default)]
pub struct Slots([Option<u8>; 2]);
impl Pool for Slots {
    fn put(&mut self, sample: u8) -> Option<usize> {
        let i = self.0.iter().position(Option::is_none)?;
        self.0[i] = Some(sample);
        Some(i)
    }
    fn take(&mut self, i: usize) -> Option<u8> {
        self.0.get_mut(i)?.take()
    }
}
#[derive(Clone, Copy)]
pub struct Job(Id, usize);

/// FIFO admission with late binding. A failed push retains no job. Pop must
/// return each accepted job once in order. No naked job or pool key escapes.
pub struct Inbox<R, Q, B> {
    table: R,
    queue: Q,
    pool: B,
    pending: [usize; 2],
}
impl<R: Bindings, Q: Queue<Job>, B: Pool> Default for Inbox<R, Q, B> {
    fn default() -> Self {
        Self {
            table: R::empty(),
            queue: Q::default(),
            pool: B::default(),
            pending: [0; 2],
        }
    }
}
#[derive(Debug, PartialEq, Eq)]
pub enum Rejected {
    Missing,
    Storage,
    Queue,
}
fn slot(id: Id) -> Option<usize> {
    match id.0 {
        1 | 2 => Some(id.0 as usize - 1),
        _ => None,
    }
}
impl<R: Bindings, Q: Queue<Job>, B: Pool> Inbox<R, Q, B> {
    pub fn bind(&mut self, id: Id, e: usize) -> Result<(), RegisterError> {
        if slot(id).is_none() || e == 0 {
            return Err(RegisterError::Invalid);
        }
        self.table.bind(id, e)
    }
    pub fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        let i = slot(id).ok_or(RegisterError::Invalid)?;
        if self.pending[i] != 0 {
            return Err(RegisterError::Busy);
        }
        self.table.remove(id)
    }
    pub fn post(&mut self, id: Id, v: u8) -> Result<(), Rejected> {
        let i = slot(id).ok_or(Rejected::Missing)?;
        self.table.get(id).ok_or(Rejected::Missing)?;
        let k = self.pool.put(v).ok_or(Rejected::Storage)?;
        if !self.queue.push(Job(id, k)) {
            assert!(self.pool.take(k) == Some(v));
            return Err(Rejected::Queue);
        }
        self.pending[i] += 1;
        Ok(())
    }
    /// Removes the pending binding and returns the payload by value before dispatch.
    pub fn receive(&mut self) -> Option<(usize, u8)> {
        let Job(id, k) = self.queue.pop()?;
        let entry = self.table.get(id).expect("pending registration");
        self.pending[slot(id).unwrap()] -= 1;
        Some((entry, self.pool.take(k).expect("reserved sample")))
    }
}
#[derive(Default)]
enum Device<'a> {
    #[default]
    Idle,
    Active(Loan<'a, 1>),
    Halted(Stopped<'a, 1>),
}
pub struct Sampler<'a, P: Protocol, Q, const L: u32 = { u32::MAX }, T: Tasks = Dynamic> {
    tasks: T,
    port: Channel<'a, P, 1, Q, L>,
    device: Device<'a>,
    sample: Option<u8>,
}
impl<'a, P: Protocol, Q: Transport<P::Record>, const L: u32, T: Tasks> Sampler<'a, P, Q, L, T> {
    pub fn new(bytes: &'a mut [u8; 1]) -> Self {
        let tasks = T::boot();
        Self {
            tasks,
            port: Channel::new(bytes).unwrap(),
            device: Device::Idle,
            sample: None,
        }
    }
    pub fn start(&mut self) -> Result<(), Refusal> {
        self.device = Device::Active(self.port.submit()?);
        self.tasks.suspend();
        Ok(())
    }
    pub fn write(&mut self, v: u8) -> bool {
        let Device::Active(w) = &mut self.device else {
            return false;
        };
        w.bytes()[0] = v;
        true
    }
    pub fn stop(&mut self) -> bool {
        match core::mem::take(&mut self.device) {
            Device::Active(w) => {
                self.device = Device::Halted(w.stop());
                true
            }
            other => {
                self.device = other;
                false
            }
        }
    }
    pub fn release(&mut self) -> bool {
        match core::mem::take(&mut self.device) {
            Device::Halted(token) => {
                assert!(self.port.give_back(token).is_ok());
                true
            }
            other => {
                self.device = other;
                false
            }
        }
    }
    pub fn signal(&mut self) -> Notice {
        self.port.advance_device()
    }
    pub fn cancel(&mut self) -> bool {
        if !self.port.cancel() {
            return false;
        }
        self.tasks.resume();
        true
    }
    pub fn restart(&mut self) {
        self.cancel();
        self.tasks.replace();
        self.sample = None;
    }
    pub fn reset(&mut self) -> bool {
        self.port.reset()
    }
    pub fn dispatch(&mut self, callback: impl FnOnce(&mut Self, u8)) -> bool {
        let Some([sample]) = self.port.poll() else {
            return false;
        };
        self.sample = Some(sample);
        self.tasks.resume();
        // No writes to the old request after the callback. It can restart slot 1.
        callback(self, sample);
        true
    }
    pub fn state(&self) -> (usize, Phase, Option<u8>) {
        (self.tasks.running(), self.port.phase(), self.sample)
    }
}
impl<Q: Transport<()>, const L: u32, T: Tasks> Sampler<'_, Draining, Q, L, T> {
    pub fn drain(&mut self) -> bool {
        self.port.drain()
    }
}

/// One synchronous value in, one owned result out. No completion handle escapes.
pub trait Step {
    fn process(&mut self, value: u8) -> u8;
}

/// Storage belongs to the caller. Each binding has its own state and task policy.
pub trait Stage<C: Tasks> {
    type Storage: Default;
    fn bind(storage: &mut Self::Storage) -> impl Step;
}

/// Drive the original single-terminal channel to completion within one call.
pub struct ChannelStage;
impl<C: Tasks> Stage<C> for ChannelStage {
    type Storage = [u8; 1];
    fn bind(storage: &mut Self::Storage) -> impl Step {
        Sampler::<crate::transfer::OneShot, crate::request::Ring<()>, { u32::MAX }, C>::new(storage)
    }
}
impl<C: Tasks> Step
    for Sampler<'_, crate::transfer::OneShot, crate::request::Ring<()>, { u32::MAX }, C>
{
    fn process(&mut self, value: u8) -> u8 {
        assert!(self.start().is_ok());
        assert!(self.write(value) && self.stop() && self.release());
        assert!(self.signal() == Notice::Queued);
        let mut sample = 0;
        assert!(self.dispatch(|_, v| sample = v));
        sample
    }
}

/// For owned samples completed on this control flow, with no external writer.
pub struct InlineStage;
struct Inline<C>(C);

impl<C: Tasks> Stage<C> for InlineStage {
    type Storage = ();
    fn bind(_: &mut ()) -> impl Step {
        Inline(C::boot())
    }
}

impl<C: Tasks> Step for Inline<C> {
    fn process(&mut self, value: u8) -> u8 {
        self.0.suspend();
        self.0.resume();
        value
    }
}
