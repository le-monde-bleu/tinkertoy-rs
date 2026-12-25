//! Single task, no timer-driven moisture events. Keep the R36 ARM
//! exception port and the same one-stack boot message.
use tinkertoy_rs::task::*;
#[path = "../../platforms/arm/board/machine.rs"]
#[allow(dead_code)]
mod machine;

const ROLE: u8 = 0;
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const GATEWAY: u8 = 2;
const THERMAL: u8 = 15;
const COUNT: usize = 1;
const STACK: usize = 1024;
const STRIDE: usize = STACK + tinkertoy_rs::heap::HEADER;
pub(super) struct State;
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        match r {
            Request::Receive => while machine::read_byte().is_some() {},
            Request::Tick => {}
            _ => machine::output(r, f),
        }
        f as *mut Frame as usize
    }
}
extern "C" fn exit() -> ! {
    machine::halt()
}
extern "C" fn run() -> ! {
    let bytes = [crate::pipeline()];
    assert_eq!(
        machine::service(4, [bytes.as_ptr() as usize, bytes.len(), 0]),
        1
    );
    loop {
        machine::wait()
    }
}
pub(super) fn start() -> (State, usize) {
    let top = machine::stack_tops()[0];
    machine::require(top == machine::bottom() + STACK);
    (State, machine::frame(top, run as usize))
}
