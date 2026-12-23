#![forbid(unsafe_code)]
use super::*;
#[path = "../shared/edge.rs"]
mod common;
pub use common::State;
fn start_peer() {
    ready()
}
impl State {
    pub fn new() -> (Self, usize) {
        write(&message(0, (top(0) - SIZE) as u32));
        (Self::default(), frame(top(0), common::run as usize))
    }
    pub fn current(&self) -> usize {
        0
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        sp
    }
    pub fn service(&mut self, sp: usize, r: Request) -> usize {
        self.route_call(sp, r.code, r.a, |n| reply(sp, n))
    }
}
