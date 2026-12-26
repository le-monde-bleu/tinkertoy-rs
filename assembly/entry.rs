//! Minimal cooperative image. The foundation knows neither the application nor its policy.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(tt_open))]
compile_error!("use the startup linker");
use application::System as Selected;
use tt_startup::{Device, Policy, System, Trap};
const COUNT: usize = if Selected::WORKER.is_some() { 2 } else { 1 };
struct Cooperative;
impl Policy<COUNT> for Cooperative {
    const TIMER: bool = Selected::TIMER;
    const RX: bool = Selected::RX;
    const CUSTOM: bool = false;
    const STACKS: [usize; COUNT] = [tt_startup::DEFAULT; COUNT];
    fn boot() -> Self {
        Self
    }
    fn dispatch(&mut self, id: usize, trap: Trap, _: u32) -> (usize, u32) {
        if trap == Trap::Service(2) && COUNT == 2 {
            (id ^ 1, 0)
        } else {
            (id, u32::MAX)
        }
    }
    fn main(io: Device) -> ! {
        Selected::start(io)
    }
    fn worker(_: Device) -> ! {
        Selected::WORKER.unwrap()(tt_startup::pass)
    }
}
tt_startup::install!(crate::Cooperative, crate::COUNT);
