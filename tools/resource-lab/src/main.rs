#![no_std]
#![no_main]
#![forbid(unsafe_code)]
mod model;
use tt_startup::{Console, Device, Event, Policy, Trap, DEFAULT};
struct Driver;
impl Policy<1> for Driver {
    const TIMER: bool = false;
    const RX: bool = true;
    const STACKS: [usize; 1] = [DEFAULT];
    fn boot() -> Self {
        Self
    }
    fn dispatch(&mut self, _: usize, _: Trap, _: u32) -> (usize, u32) {
        (0, 0)
    }
    fn main(mut io: Device) -> ! {
        let mut system = model::System::default();
        io.send(0x73);
        loop {
            match io.poll() {
                Some(Event::Byte(b)) => io.send(system.step(b)),
                None => core::hint::spin_loop(),
                _ => io.fail(),
            }
        }
    }
}
tt_startup::install!(crate::Driver, 1);
