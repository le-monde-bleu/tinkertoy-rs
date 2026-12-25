//! Dedicated four-slot binding. No event application or sensor handlers.
use crate::app::State;
#[path = "../../../platforms/arm/board/machine.rs"]
#[allow(dead_code)]
mod machine;
pub(super) use machine::{base, frame, output, service, stack_tops};
const ROLE: u8 = 3;
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const GATEWAY: u8 = 2;
const THERMAL: u8 = 15;
const COUNT: usize = 4;
const STACK: usize = 1024;
const STRIDE: usize = STACK + tinkertoy_rs::heap::HEADER;
pub(super) fn emit(bytes: &[u8]) -> bool {
    service(4, [bytes.as_ptr() as usize, bytes.len(), 0]) == bytes.len() as u32
}
pub(super) extern "C" fn idle() -> ! {
    loop {
        machine::wait()
    }
}
extern "C" fn exit() -> ! {
    service(2, [0; 3]);
    machine::halt()
}
