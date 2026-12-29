use super::{Driver, Op};
use tt_irrigation::protocol::message;
use tt_startup::{invoke, write, Action, Config, Device, Startup, DEFAULT};
pub struct Port;
pub fn call(op: Op, arg: u32) -> u32 {
    invoke(op as u8, arg)
}
pub fn emit(kind: u16) {
    write(&message(kind, 0))
}
pub(super) fn finish() -> ! {
    call(Op::Done, 0);
    unreachable!()
}
pub fn post(h: Result<Option<tt_startup::Handler>, tt_modules::execution::Error>) -> Action {
    match h {
        Ok(Some(f)) => Action::Enter(f),
        Ok(None) => Action::Run(0, 0),
        Err(_) => Action::Run(0, u32::MAX),
    }
}
// Both event nodes use a single idle frame and the same UART handshake.
impl Config<1> for Driver {
    const RX: bool = true;
    const TIMER: bool = super::TIMER;
    const DEPTH: usize = super::DEPTH;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self::new()
    }
    fn greet(base: u32, send: fn(&[u8])) {
        send(&message(super::HELLO, base))
    }
    fn main(_: Device) -> ! {
        loop {
            tt_startup::wait()
        }
    }
}
