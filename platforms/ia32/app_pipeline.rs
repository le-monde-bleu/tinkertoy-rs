#![forbid(unsafe_code)]
use super::*;
pub struct State;
impl State {
    pub fn new() -> (Self, usize) {
        (Self, frame(top(0), run as usize))
    }
    pub fn current(&self) -> usize {
        0
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        sp
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        while read_byte().is_some() {}
        sp
    }
    pub fn service(&mut self, sp: usize, _: Request) -> usize {
        reply(sp, u32::MAX);
        sp
    }
}
extern "C" fn run() -> ! {
    ready();
    emit(&[crate::pipeline()]);
    loop {
        wait_for_irq()
    }
}
