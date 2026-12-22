#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    modules::Scheduler,
    scheduler::{assembly::*, Error, State},
};
use State::*;
pub struct Scan {
    state: [State; 2],
    level: [u8; 2],
}
impl Scheduler for Scan {
    fn empty() -> Self {
        Self {
            state: [Vacant; 2],
            level: [0; 2],
        }
    }
}
impl Schedule<2, 4, true> for Scan {
    fn current(&self) -> Option<usize> {
        self.state.iter().position(|s| *s == Running)
    }
    fn state(&self, id: usize) -> Option<State> {
        self.state.get(id).copied()
    }
    fn level(&self, id: usize) -> Option<usize> {
        self.state(id)
            .filter(|s| *s != Vacant)
            .map(|_| self.level[id] as usize)
    }
    fn remaining(&self, _: usize) -> Option<u16> {
        None
    }
}
impl Scan {
    fn check(&self, id: usize, expected: State) -> Result<(), Error> {
        if self.state(id).ok_or(Error::InvalidTask)? != expected {
            return Err(Error::WrongState);
        }
        Ok(())
    }
    fn select(&mut self, rotate_equal: bool) -> Outcome {
        let mut best = self.current();
        for i in 0..2 {
            if self.state[i] == Ready
                && best.is_none_or(|b| {
                    self.level[i] > self.level[b]
                        || (rotate_equal && self.level[i] == self.level[b])
                })
            {
                best = Some(i)
            }
        }
        if let Some(i) = self.current() {
            self.state[i] = Ready
        }
        if let Some(i) = best {
            self.state[i] = Running
        }
        Ok(best)
    }
}
impl Handle<Create> for Scan {
    fn send(&mut self, Create(i, p): Create) -> Outcome {
        if p >= 4 {
            return Err(Error::InvalidLevel);
        }
        self.check(i, Vacant)?;
        self.level[i] = p as u8;
        self.state[i] = Ready;
        self.select(false)
    }
}
impl Handle<Block> for Scan {
    fn send(&mut self, _: Block) -> Outcome {
        let i = self.current().ok_or(Error::Idle)?;
        self.state[i] = Blocked;
        self.select(false)
    }
}
impl Handle<Wake> for Scan {
    fn send(&mut self, Wake(i): Wake) -> Outcome {
        self.check(i, Blocked)?;
        self.state[i] = Ready;
        // Wake queues the previous runner behind its equal-priority peer.
        self.select(true)
    }
}
impl Handle<Terminate> for Scan {
    fn send(&mut self, _: Terminate) -> Outcome {
        let i = self.current().ok_or(Error::Idle)?;
        self.state[i] = Vacant;
        self.select(false)
    }
}
impl Handle<Kill> for Scan {
    fn send(&mut self, Kill(i): Kill) -> Outcome {
        match self.state(i).ok_or(Error::InvalidTask)? {
            Vacant | Running => return Err(Error::WrongState),
            _ => self.state[i] = Vacant,
        }
        self.select(false)
    }
}
