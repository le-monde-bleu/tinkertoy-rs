//! Independent two-slot service. Only the public Pool and the phase vocabulary are shared.
//! The producer side calls seal/release for a live writer; clients only present keys.
use super::{consumer, producer};
use tt_modules::services::{
    full::Phase::{self, *},
    pool::*,
};
pub struct Store(Pool<(), 2, 1>);
impl Default for Store {
    fn default() -> Self {
        Self(Pool::new())
    }
}
#[derive(Clone, Copy)]
pub struct Key<'a>(&'a Store, usize, u32);
struct Entry<'a> {
    rx: Receiver<'a, (), 1>,
    ticket: Option<Ticket<'a, (), 1>>,
    w: Option<Writer<'a, (), 1>>,
    sealed: Option<Complete<'a, (), 1>>,
    value: Option<[u8; 1]>,
    state: Phase,
}
pub struct Service<'a> {
    pool: &'a Store,
    slots: [Entry<'a>; 2],
    notice: Option<usize>,
}
impl<'a> Service<'a> {
    pub fn new(pool: &'a Store) -> Self {
        Self {
            pool,
            notice: None,
            slots: core::array::from_fn(|i| Entry {
                rx: pool.0.attach(i).unwrap(),
                ticket: None,
                w: None,
                sealed: None,
                value: None,
                state: Free,
            }),
        }
    }
    fn valid(&self, k: Key<'a>, p: Phase) -> bool {
        let e = &self.slots[k.1];
        core::ptr::eq(self.pool, k.0)
            && e.state == p
            && e.ticket.is_some_and(|t| t.sequence() == k.2)
    }
    pub fn issue(&mut self, i: usize, v: u8) -> Option<Key<'a>> {
        let e = self.slots.get_mut(i)?;
        if e.state != Free {
            return None;
        }
        let t = e.rx.request().ok()?;
        let k = t.sequence();
        let mut w = self.pool.0.grant(i, k).unwrap();
        producer::fill(&mut w, v);
        e.w = Some(w);
        e.ticket = Some(t);
        e.state = Writing;
        Some(Key(self.pool, i, k))
    }
    pub fn cancel(&mut self, k: Key<'a>) -> bool {
        if !self.valid(k, Writing) {
            return false;
        }
        self.slots[k.1].state = Cancelled;
        true
    }
    pub fn seal(&mut self, i: usize) {
        let e = &mut self.slots[i];
        e.sealed = Some(e.w.take().unwrap().finish().ok().unwrap())
    }
    pub fn complete(&mut self, k: Key<'a>) -> bool {
        if !self.valid(k, Writing) {
            return false;
        }
        let e = &mut self.slots[k.1];
        if e.sealed.is_none() && e.value.is_none() {
            return false;
        }
        e.state = Filled;
        true
    }
    pub fn release(&mut self, i: usize) {
        // The fixed one-byte producer has filled even a cancelled frame.
        let e = &mut self.slots[i];
        if let Some(w) = e.w.take() {
            e.sealed = Some(w.finish().ok().unwrap())
        }
        if let Some(x) = e.sealed.take() {
            x.publish();
            e.value = e.rx.take(e.ticket.unwrap());
        }
    }
    pub fn stopped(&mut self, k: Key<'a>) -> bool {
        let cancel = self.valid(k, Cancelled);
        if !cancel && !self.valid(k, Filled) {
            return false;
        }
        let e = &mut self.slots[k.1];
        if e.value.is_none() {
            return false;
        }
        if cancel {
            e.value = None;
            e.ticket = None;
            e.state = Free
        } else {
            e.state = Pending
        }
        true
    }
    pub fn notify(&mut self, k: Key<'a>) -> bool {
        if self.notice.is_some() || !self.valid(k, Pending) {
            return false;
        }
        self.notice = Some(k.1);
        self.slots[k.1].state = Notified;
        true
    }
    pub fn claim(&mut self, k: Key<'a>, caller: u8) -> bool {
        if caller as usize != k.1 || self.notice != Some(k.1) || !self.valid(k, Notified) {
            return false;
        }
        self.slots[k.1].state = Held;
        true
    }
    pub fn consume(&mut self, s: &mut crate::Sink, ready: bool) -> Option<bool> {
        let e = &mut self.slots[self.notice?];
        if e.state != Held {
            return None;
        }
        let ok = consumer::consume(s, e.value.as_ref()?, ready);
        if ok {
            self.notice = None;
            e.state = Committed
        } else {
            e.state = Notified
        }
        Some(ok)
    }
    pub fn ack(&mut self, k: Key<'a>) -> bool {
        if !self.valid(k, Committed) {
            return false;
        }
        let e = &mut self.slots[k.1];
        e.value = None;
        e.ticket = None;
        e.state = Free;
        true
    }
    pub fn phase(&self, i: usize) -> Phase {
        self.slots[i].state
    }
}
