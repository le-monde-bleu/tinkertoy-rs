use super::Op;
use tt_irrigation::protocol::message;
use tt_startup::{invoke, write, Action};
pub struct Port;
pub fn call(op: Op, arg: u32) -> u32 {
    invoke(op as u8, arg)
}
pub fn emit(kind: u16) {
    write(&message(kind, 0))
}
pub fn finish() -> ! {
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
pub fn idle() -> ! {
    loop {
        tt_startup::wait()
    }
}
