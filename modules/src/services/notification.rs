//! Two permanent tasks. Slot 0 waits, slot 1 acknowledges the matching tag.
//! The acknowledgement is prepared on entry and observed only on resumption.
use crate::{
    dispatcher::{Decision, Request},
    scheduler::{
        assembly::{Block, Handle, Schedule, Wake},
        State,
    },
    syscall::Call,
};

pub const WAIT: u8 = 17;
pub const NOTIFY: u8 = 16;
pub fn wait(port: &mut impl Call<WAIT>, tag: u8) -> Result<(), u32> {
    let v = port.call(tag.into());
    if v == 0x7100 | u32::from(tag) {
        Ok(())
    } else {
        Err(v)
    }
}
pub fn notify(port: &mut impl Call<NOTIFY>, tag: u8) -> Result<(), u32> {
    let v = port.call(tag.into());
    if v == 0x8200 | u32::from(tag) {
        Ok(())
    } else {
        Err(v)
    }
}

pub struct Pair<S> {
    scheduler: S,
    pending: Option<u8>,
}
impl<S> Pair<S> {
    pub fn new(scheduler: S) -> Self {
        Self {
            scheduler,
            pending: None,
        }
    }
    pub fn scheduler(&self) -> &S {
        &self.scheduler
    }
}
impl<S: Schedule<2, 1, true>> Pair<S> {
    pub fn receive(&mut self, r: Request) -> Decision
    where
        S: Handle<Block>,
    {
        let Ok(tag) = u8::try_from(r.value) else {
            return r.deny();
        };
        if r.id != WAIT
            || r.caller != 0
            || self.scheduler.current() != Some(0)
            || self.pending.is_some()
            || self.scheduler.state(1) != Some(State::Ready)
        {
            return r.deny();
        }
        match self.scheduler.send(Block) {
            Ok(Some(next)) => {
                self.pending = Some(tag);
                r.resume(next, 0x7100 | r.value)
            }
            Err(_) => r.deny(),
            Ok(None) => panic!("blocking lost the ready peer"),
        }
    }
    pub fn wake(&mut self, r: Request) -> Decision
    where
        S: Handle<Wake>,
    {
        if r.id != NOTIFY
            || r.caller != 1
            || self.scheduler.current() != Some(1)
            || self.pending.map(u32::from) != Some(r.value)
        {
            return r.deny();
        }
        match self.scheduler.send(Wake(0)) {
            Ok(Some(next)) => {
                self.pending = None;
                r.resume(next, 0x8200 | r.value)
            }
            Err(_) => r.deny(),
            Ok(None) => panic!("wake lost both tasks"),
        }
    }
}
