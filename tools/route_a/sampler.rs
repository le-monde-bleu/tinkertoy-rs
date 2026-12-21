//! Executable R10/R11 comparison, shared by host tests and ARM footprint probes.
//! One background task, one recyclable sampler. All calls are serialized.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
};
type Tasks = Controller<FreeList<2>, Constant<8>, 2, 4, true>;

pub use tinkertoy_rs::request::*;
// Deliberately weak experimental baselines stay out of the component library.
#[derive(Default)]
pub struct Slot;
impl Rule for Slot {
    type Key = ();
    fn begin(&mut self) -> Option<()> {
        Some(())
    }
    fn accept(&mut self, _: ()) -> bool {
        true
    }
}
#[derive(Default)]
pub struct Drain;
impl Rule for Drain {
    type Key = ();
    const DRAIN: bool = true;
    fn begin(&mut self) -> Option<()> {
        Some(())
    }
    fn accept(&mut self, _: ()) -> bool {
        true
    }
}
#[derive(Default)]
pub struct Generation(u32);
impl Rule for Generation {
    type Key = u32;
    fn begin(&mut self) -> Option<u32> {
        Some(self.0)
    }
    fn accept(&mut self, k: u32) -> bool {
        k == self.0
    }
    fn restart(&mut self) {
        self.0 = self.0.checked_add(1).expect("task generation exhausted")
    }
}
/// Local counter only works for permanently private completion channels.
#[derive(Default)]
pub struct Local(u32);
impl Rule for Local {
    type Key = u32;
    fn begin(&mut self) -> Option<u32> {
        self.0 = self.0.checked_add(1)?;
        Some(self.0)
    }
    fn accept(&mut self, k: u32) -> bool {
        k == self.0
    }
}
pub struct Sampler<R: Rule, Q, S> {
    tasks: Tasks,
    channel: RequestDomain<R, Q, S>,
}
impl<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>> Sampler<R, Q, S> {
    pub fn new() -> Self {
        let mut tasks = Tasks::new(Allocator::new(FreeList::<2>::new(128)), 2);
        assert_eq!(tasks.create(64, 1, |b| Some(b.offset())), Ok(0));
        assert_eq!(tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
        Self {
            tasks,
            channel: RequestDomain::default(),
        }
    }
    pub fn start(&mut self, value: u8) -> bool {
        if !self.channel.start(value) {
            return false;
        }
        self.tasks.block().unwrap();
        true
    }
    pub fn tick(&mut self) -> bool {
        match self.channel.tick() {
            Poll::Idle => false,
            Poll::Queued => true,
            Poll::Overflow(wake) => {
                if wake {
                    self.tasks.wake(1).unwrap();
                }
                false
            }
        }
    }
    pub fn cancel(&mut self) -> u8 {
        let (wake, cost) = self.channel.cancel();
        if wake {
            self.tasks.wake(1).unwrap();
        }
        cost
    }
    pub fn restart(&mut self) -> u8 {
        let (wake, cost) = self.channel.restart();
        if wake {
            self.tasks.wake(1).unwrap();
        }
        self.tasks.kill(1).unwrap();
        assert_eq!(self.tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
        cost
    }
    pub fn deliver(&mut self) -> bool {
        let val = self.channel.deliver();
        self.commit(val)
    }
    #[allow(dead_code)]
    pub fn forward_to(&mut self, target: &mut Self) -> bool {
        let val = self.channel.forward_to(&mut target.channel);
        target.commit(val)
    }
    fn commit(&mut self, val: Option<u8>) -> bool {
        let Some(_) = val else { return false };
        self.tasks.wake(1).unwrap();
        true
    }
    pub fn state(&self) -> (usize, Option<u8>) {
        (self.tasks.current().unwrap(), self.channel.sample())
    }
}
