//! PIT and COM1 adapt to the shared, serialized sampling session.
#![forbid(unsafe_code)]
use super::*;
#[path = "../shared/session.rs"]
mod session;
pub struct State(session::State);
impl State {
    pub fn new() -> (Self, usize) {
        write(&message(0, (top(0) - SIZE) as u32));
        (
            Self(session::State::default()),
            frame(top(0), consumer as usize),
        )
    }
    pub fn current(&self) -> usize {
        0
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        self.0.advance();
        sp
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        while let Some(b) = read_byte() {
            self.0.byte(b)
        }
        sp
    }
    pub fn service(&mut self, sp: usize, r: Request) -> usize {
        reply(
            sp,
            if r.code == 3 {
                self.0.fetch()
            } else {
                u32::MAX
            },
        );
        sp
    }
}
extern "C" fn consumer() -> ! {
    let mut app = application::App::default();
    let mut pool = crate::Storage::default();
    let mut delivery = tinkertoy_rs::interaction::Delivery::default();
    ready();
    loop {
        if let Some(bytes) = delivery.poll(|| call(3, 0, 0), &mut app, &mut pool) {
            emit(&bytes)
        }
        wait_for_irq()
    }
}
