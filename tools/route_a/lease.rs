//! Serialized device adapter and real two-slot task controller for R14.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
    transfer::{Channel, Draining, Loan, Notice, Phase, Protocol, Refusal, Stopped, Transport},
};

type Tasks = Controller<FreeList<2>, Constant<8>, 2, 4, true>;
#[derive(Default)]
enum Device<'a> {
    #[default]
    Idle,
    Active(Loan<'a, 1>),
    Halted(Stopped<'a, 1>),
}
pub struct Sampler<'a, P: Protocol, Q, const L: u32 = { u32::MAX }> {
    tasks: Tasks,
    port: Channel<'a, P, 1, Q, L>,
    device: Device<'a>,
    sample: Option<u8>,
}
impl<'a, P: Protocol, Q: Transport<P::Record>, const L: u32> Sampler<'a, P, Q, L> {
    pub fn new(bytes: &'a mut [u8; 1]) -> Self {
        let mut tasks = Tasks::new(Allocator::new(FreeList::<2>::new(128)), 2);
        assert_eq!(tasks.create(64, 1, |b| Some(b.offset())), Ok(0));
        assert_eq!(tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
        Self {
            tasks,
            port: Channel::new(bytes).unwrap(),
            device: Device::Idle,
            sample: None,
        }
    }
    pub fn start(&mut self) -> Result<(), Refusal> {
        self.device = Device::Active(self.port.submit()?);
        self.tasks.block().unwrap();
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
                self.port.give_back(token).unwrap();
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
        self.tasks.wake(1).unwrap();
        true
    }
    pub fn restart(&mut self) {
        self.cancel();
        self.tasks.kill(1).unwrap();
        assert_eq!(self.tasks.create(64, 3, |b| Some(b.offset())), Ok(1));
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
        self.tasks.wake(1).unwrap();
        // No writes to the old request after the callback. It can restart slot 1.
        callback(self, sample);
        true
    }
    pub fn state(&self) -> (usize, Phase, Option<u8>) {
        (
            self.tasks.current().unwrap(),
            self.port.phase(),
            self.sample,
        )
    }
}
impl<Q: Transport<()>, const L: u32> Sampler<'_, Draining, Q, L> {
    pub fn drain(&mut self) -> bool {
        self.port.drain()
    }
}
