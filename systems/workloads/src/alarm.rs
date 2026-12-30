//! Event 2 preempts controller 1. Only the nested handler can confirm its key.
use tt_modules::execution::Events;
// A synchronous alarm requires two frames and immediate nested entry.
pub type Nested<R, const W: usize> = Events<R, 2, W, true>;
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap};
const POST: u8 = 16;
const DONE: u8 = 17;
const CONFIRM: u8 = 18;
const TAKE: u8 = 19;
pub struct Driver {
    events: super::Dispatch,
    key: Option<u32>,
    handled: bool,
}
impl Config<1> for Driver {
    const STACKS: [usize; 1] = [2048];
    const DEPTH: usize = 2;
    const RX: bool = false;
    const TIMER: bool = false;
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self {
            events: super::events(),
            key: None,
            handled: false,
        }
    }
    fn main(_: Device) -> ! {
        assert_eq!(invoke(POST, 0), 0);
        write(b"CONTROL RETURNED\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, _: Context, t: Trap, arg: u32) -> Action {
        match (self.events.current(), t) {
            (0, Trap::Service(POST)) if arg == 0 => {
                Action::Enter(self.events.post(1).unwrap().unwrap())
            }
            (1, Trap::Service(POST)) if arg != 0 && self.key.is_none() => {
                self.key = Some(arg);
                Action::Enter(self.events.post(2).unwrap().unwrap())
            }
            (2, Trap::Service(CONFIRM)) if !self.handled => {
                self.handled = true;
                Action::Run(0, self.key.unwrap())
            }
            (1, Trap::Service(TAKE)) if self.handled && self.key == Some(arg) => {
                self.handled = false;
                Action::Run(0, self.key.take().unwrap())
            }
            (2, Trap::Service(DONE)) if self.handled => {
                Action::Return(self.events.complete().unwrap())
            }
            (1, Trap::Service(DONE)) if self.key.is_none() => {
                Action::Return(self.events.complete().unwrap())
            }
            _ => Action::Run(0, 0),
        }
    }
}
pub fn report(key: u32, v: u8) -> Option<u32> {
    let reading = tt_temperature::sample(40, v.into()).unwrap();
    if !tt_temperature::overheated(reading) {
        return None;
    }
    assert_ne!(key, 0);
    invoke(POST, key);
    assert_eq!(invoke(TAKE, key), key);
    assert_eq!(invoke(TAKE, key), 0);
    Some(key)
}
pub fn finish() -> ! {
    invoke(DONE, 0);
    unreachable!()
}
pub(super) extern "C" fn urgent() -> ! {
    assert_ne!(invoke(CONFIRM, 0), 0);
    write(b"THERMAL PREEMPT 2\n");
    finish()
}
