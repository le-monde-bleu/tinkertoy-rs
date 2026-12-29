#![no_std]
#![no_main]
#![forbid(unsafe_code)]
mod event_port;
use demo_monitor::App;
use event_port::*;
use irrigation_protocol::*;
use tt_irrigation::Input;
use tt_modules::execution::{Events, Registry};
use tt_startup::{Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};
impl SensorPort for Port {
    fn level(&self) -> u32 {
        call(3, 0)
    }
    fn post(&mut self, w: Watch) {
        call(1, if w == Watch::ForDry { 2 } else { 3 });
    }
    fn report(&mut self, w: Watch) -> bool {
        emit(if w == Watch::ForDry { DRY } else { WET });
        true
    }
    fn watch(&mut self, w: Watch) {
        call(0, if w == Watch::ForDry { 1 } else { 4 });
    }
}
extern "C" fn read() -> ! {
    App::read(&mut Port, Watch::ForDry);
    finish()
}
extern "C" fn other() -> ! {
    App::read(&mut Port, Watch::ForWet);
    finish()
}
extern "C" fn dry() -> ! {
    App::notify(&mut Port, Watch::ForDry);
    finish()
}
extern "C" fn wet() -> ! {
    App::notify(&mut Port, Watch::ForWet);
    finish()
}
struct Driver {
    events: Events<Registry<4>, 3, 3, true>,
    input: Input,
    level: u32,
    ticks: u16,
}
impl Config<1> for Driver {
    const RX: bool = true;
    const TIMER: bool = true;
    const DEPTH: usize = 3;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Driver {
    type State = Self;
    fn greet(base: u32, send: fn(&[u8])) {
        send(&message(0, base))
    }
    fn main(_: Device) -> ! {
        idle()
    }
    fn boot() -> Self {
        Self {
            events: Events::new(Registry([None, Some(read), Some(dry), Some(wet)])),
            level: 0,
            ticks: 0,
            input: Input::default(),
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, v: u32) -> Action {
        let active = self.events.current();
        match t {
            Trap::Receive => {
                while let Some((k, x)) = self.input.next(c.read) {
                    if k == MOISTURE {
                        self.level = x
                    }
                }
            }
            Trap::Tick => {
                self.ticks += 1;
                if self.ticks == if cfg!(target_arch = "arm") { 5000 } else { 10 } {
                    self.ticks = 0;
                    if active == 0 {
                        return post(self.events.post(1));
                    }
                }
            }
            Trap::Service(16) if matches!((active, v), (2, 4) | (3, 1)) => self
                .events
                .bind(1, Some(if v == 1 { read } else { other }))
                .unwrap(),
            Trap::Service(17) if active == 1 && matches!(v, 2 | 3) => {
                return post(self.events.post(v as usize))
            }
            Trap::Service(18) if active != 0 => {
                return Action::Return(self.events.complete().unwrap())
            }
            Trap::Service(19) if active == 1 => return Action::Run(0, self.level),
            _ => return Action::Run(0, u32::MAX),
        }
        Action::Run(0, 0)
    }
}
tt_startup::install!(crate::Driver, 1);
