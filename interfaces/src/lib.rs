#![no_std]
#![forbid(unsafe_code)]

pub trait Priority {
    fn priority(&self) -> u8;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State {
    Vacant,
    Ready,
    Running,
    Blocked,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Id(pub u8);
impl Id {
    /// Static service slots, never truncate a raw syscall argument.
    pub fn service(n: u32) -> Option<Self> {
        match n {
            1 => Some(Self(1)),
            2 => Some(Self(2)),
            3 => Some(Self(3)),
            _ => None,
        }
    }
}
impl Priority for Id {
    fn priority(&self) -> u8 {
        self.0
    }
}

pub mod modules;
