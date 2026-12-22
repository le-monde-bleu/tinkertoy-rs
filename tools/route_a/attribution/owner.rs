//! Independent single-client reference. EARLY is a negative control only.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    interaction::{Error, Message, ResultKind},
    transfer::{Protocol, Retirement as R, Transport},
};

pub struct Owner<P, Q, const DYNAMIC: bool, const EARLY: bool, const CHECK: bool> {
    inbox: Q,
    id: u16,
    left: u16,
    held: Option<Message>,
    blocked: bool,
    runtime: Option<R>,
    pending: bool,
    marker: core::marker::PhantomData<P>,
}
impl<P: Protocol, Q: Transport<Message>, const D: bool, const E: bool, const C: bool> Default
    for Owner<P, Q, D, E, C>
{
    fn default() -> Self {
        Self {
            inbox: Q::default(),
            id: 0,
            left: 0,
            held: None,
            blocked: false,
            runtime: if D {
                Some(core::hint::black_box(P::RETIRE))
            } else {
                None
            },
            pending: false,
            marker: core::marker::PhantomData,
        }
    }
}
impl<P: Protocol, Q: Transport<Message>, const D: bool, const E: bool, const C: bool>
    Owner<P, Q, D, E, C>
{
    fn mode(&self) -> R {
        if D {
            self.runtime.unwrap()
        } else {
            P::RETIRE
        }
    }
    fn waiting(&self) -> bool {
        if C {
            assert_eq!(self.pending, self.left != 0)
        }
        self.left != 0
    }
    pub fn begin(&mut self, client: u8, ticks: u16) -> Result<u16, Error> {
        if client != 0 || ticks == 0 {
            return Err(Error::Invalid);
        }
        if self.blocked || self.waiting() || self.held.is_some() {
            return Err(Error::Busy);
        }
        self.id = self.id.checked_add(1).ok_or(Error::Exhausted)?;
        self.left = ticks;
        self.pending = C;
        Ok(self.id)
    }
    fn finish(&mut self, result: ResultKind) {
        self.left = 0;
        self.pending = false;
        self.blocked = !E
            && match self.mode() {
                R::Tagged => false,
                R::Single => !matches!(result, ResultKind::Data(_)),
                R::Drain => true,
            };
        let m = Message {
            client: 0,
            id: self.id,
            result,
        };
        if !self.inbox.push(m) {
            self.held = Some(m)
        }
    }
    pub fn cancel(&mut self, client: u8, id: u16) -> bool {
        if client != 0 || !self.waiting() || id != self.id {
            return false;
        }
        self.finish(ResultKind::Cancelled);
        true
    }
    pub fn response(&mut self, id: u16, x: u8) -> bool {
        if self.mode() == R::Tagged {
            if id == 0 || id != self.id {
                return false;
            }
        } else if id != 0 {
            return false;
        }
        if self.blocked {
            if self.mode() == R::Single {
                self.blocked = false
            }
            return false;
        }
        if !self.waiting() {
            return false;
        }
        self.finish(ResultKind::Data(x));
        true
    }
    pub fn tick(&mut self) {
        if self.waiting() {
            if self.left == 1 {
                self.finish(ResultKind::Timeout)
            } else {
                self.left -= 1
            }
        }
    }
    pub fn barrier(&mut self, id: u16) -> bool {
        if self.mode() != R::Drain || !self.blocked || id != self.id {
            return false;
        }
        self.blocked = false;
        true
    }
    pub fn receive(&mut self) -> Option<Message> {
        let m = self.inbox.pop()?;
        if let Some(x) = self.held.take() {
            assert!(self.inbox.push(x))
        }
        Some(m)
    }
}
