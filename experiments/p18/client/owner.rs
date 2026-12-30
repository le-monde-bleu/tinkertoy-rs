pub use super::storage::Store;
use super::{consumer, producer, queue::Queue};
use tt_modules::services::full::*;
pub struct Service<'a> {
    pool: &'a Store,
    f: Full<'a, 2, 1, { u32::MAX }, Separate, Queue<'a>>,
    w: [Option<Loan<'a, 1>>; 2],
    done: [Option<Sealed<'a, 1>>; 2],
    delivery: Option<Delivery<'a>>,
}
impl<'a> Service<'a> {
    pub fn new(pool: &'a Store) -> Self {
        Self {
            pool,
            f: pool.attach().unwrap(),
            w: [None, None],
            done: [None, None],
            delivery: None,
        }
    }
    pub fn issue(&mut self, i: usize, v: u8) -> Option<Request<'a>> {
        let r = self.f.issue(i, i as u8).ok()?;
        let mut w = self.pool.lend(i, r.sequence()).unwrap();
        producer::fill(&mut w, v);
        self.w[i] = Some(w);
        Some(r)
    }
    pub fn cancel(&mut self, r: Request<'a>) -> bool {
        self.f.cancel(r, r.client())
    }
    pub fn seal(&mut self, i: usize) {
        self.done[i] = Some(self.w[i].take().unwrap().finish().ok().unwrap())
    }
    pub fn complete(&mut self, r: Request<'a>) -> bool {
        self.f.complete(r, r.sequence())
    }
    pub fn release(&mut self, i: usize) {
        if let Some(w) = self.w[i].take() {
            w.abort()
        }
        if let Some(x) = self.done[i].take() {
            x.give()
        }
    }
    pub fn stopped(&mut self, r: Request<'a>) -> bool {
        self.f.confirm_stopped(r)
    }
    pub fn notify(&mut self, r: Request<'a>) -> bool {
        self.f.notify(r)
    }
    pub fn claim(&mut self, r: Request<'a>, caller: u8) -> bool {
        let Some(d) = self.f.claim(r, caller) else {
            return false;
        };
        self.delivery = Some(d);
        true
    }
    pub fn consume(&mut self, s: &mut crate::Sink, ready: bool) -> Option<bool> {
        self.f
            .commit(self.delivery.take()?, |b| consumer::consume(s, b, ready))
            .ok()
    }
    pub fn ack(&mut self, r: Request<'a>) -> bool {
        self.f.ack(r, r.client())
    }
    pub fn phase(&self, i: usize) -> Phase {
        self.f.phase(i).unwrap()
    }
}
