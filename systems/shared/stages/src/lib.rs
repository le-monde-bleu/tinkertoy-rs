//! Mixed downstream wiring. Only the journal needs a Channel.
#![no_std]
#![forbid(unsafe_code)]
use tt_modules::services::{
    full::Endpoint,
    local::{inline, ClosedSession},
};

/// Rejection must leave the FIFO unchanged.
pub trait Jobs {
    fn push(&mut self, value: u8) -> bool;
    fn pop(&mut self) -> Option<u8>;
}
impl Jobs for Option<u8> {
    fn push(&mut self, value: u8) -> bool {
        if self.is_some() {
            return false;
        }
        *self = Some(value);
        true
    }
    fn pop(&mut self) -> Option<u8> {
        self.take()
    }
}
pub fn calibrate(input: &mut u8) -> u8 {
    input.saturating_add(2).min(125)
}

pub struct Pipeline<J, S> {
    link: Endpoint<u32>,
    last: u32,
    jobs: J,
    stage: S,
    control: ClosedSession<u8>,
}
impl<J: Jobs, S: FnMut(&mut u8) -> u8> Pipeline<J, S> {
    pub fn new(jobs: J, stage: S) -> Self {
        Self {
            link: Endpoint::new(),
            last: 0,
            jobs,
            stage,
            control: ClosedSession::default(),
        }
    }
    pub fn request(&mut self) -> Option<u32> {
        let next = self.last.checked_add(1)?;
        self.link.begin(next).ok()?;
        self.last = next;
        Some(next)
    }
    pub fn cancel(&mut self, tag: u32) -> bool {
        self.link.resolve(&tag)
    }
    pub fn response(&mut self, tag: u32, value: u8) -> bool {
        value <= 125 && self.link.resolve_if(&tag, || self.jobs.push(value))
    }
    pub fn prepare(&mut self) -> Option<u32> {
        if self.control.busy() {
            return None;
        }
        let v = inline(self.jobs.pop()?, &mut self.stage);
        // At most one admitted sample per non-wrapping request.
        Some(self.control.begin(v).unwrap())
    }
    pub fn act<R>(&mut self, key: u32, reserve: impl FnOnce(u8) -> Option<R>) -> Option<(bool, R)> {
        self.control
            .try_commit(key, |&v| Some((v >= 80, reserve(v)?)))
    }
}
