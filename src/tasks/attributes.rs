//! Independent identifier, priority and state components, including the
//! 4+2+2 bit representation from section IX.A of the paper.
use crate::{
    kernel::Priority,
    scheduler::State,
    task::{Init, Task},
};
pub trait Identifier {
    fn id(&self) -> u8;
}
pub trait MutableLevel: Priority {
    fn set_level(&mut self, p: u8) -> bool;
}
pub trait Status {
    fn state(&self) -> State;
    fn set_state(&mut self, s: State);
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(transparent)]
pub struct Packed(u8);
impl Packed {
    pub fn new(id: u8, level: u8, state: State) -> Option<Self> {
        if id >= 16 || level >= 4 {
            return None;
        }
        let mut v = Self(id | level << 4);
        v.set_state(state);
        Some(v)
    }
}
impl Identifier for Packed {
    fn id(&self) -> u8 {
        self.0 & 15
    }
}
impl Priority for Packed {
    fn priority(&self) -> u8 {
        (self.0 >> 4) & 3
    }
}
impl MutableLevel for Packed {
    fn set_level(&mut self, p: u8) -> bool {
        if p > 3 {
            return false;
        }
        self.0 = (self.0 & 0xcf) | (p << 4);
        true
    }
}
impl Status for Packed {
    fn state(&self) -> State {
        [State::Vacant, State::Ready, State::Running, State::Blocked][(self.0 >> 6) as usize]
    }
    fn set_state(&mut self, s: State) {
        let code = match s {
            State::Vacant => 0,
            State::Ready => 1,
            State::Running => 2,
            State::Blocked => 3,
        };
        self.0 = (self.0 & 63) | (code << 6)
    }
}
impl<S, I> Priority for Task<S, Packed, I> {
    fn priority(&self) -> u8 {
        self.properties.priority()
    }
}
pub struct SetLevel(pub u8);
impl<T: MutableLevel> Init<T, u8> for SetLevel {
    fn init(self, mut t: T) -> Result<T, u8> {
        if t.set_level(self.0) {
            Ok(t)
        } else {
            Err(self.0)
        }
    }
}
pub struct SetState(pub State);
impl<T: Status> Init<T, u8> for SetState {
    fn init(self, mut t: T) -> Result<T, u8> {
        t.set_state(self.0);
        Ok(t)
    }
}
