#![no_std]
#![no_main]
#![forbid(unsafe_code)]
mod event_port;
use demo_monitor::{SensorPort, Watch};
use event_port::*;
use tt_composition::machine::{activation, Routes};
use tt_irrigation::protocol::*;
use tt_irrigation::Input;
use tt_modules::execution::{Events, Registry as Handlers};
use tt_startup::{Action, Context};
tt_composition::service_ids! {
    enum Op { Bind = 16, Post = 17, Done = 18, Level = 19 }
}
impl SensorPort for Port {
    fn level(&self) -> u32 {
        call(Op::Level, 0)
    }
    fn post(&mut self, w: Watch) {
        call(Op::Post, if w == Watch::ForDry { 2 } else { 3 });
    }
    fn report(&mut self, w: Watch) -> bool {
        emit(if w == Watch::ForDry { DRY } else { WET });
        true
    }
    fn watch(&mut self, w: Watch) {
        call(Op::Bind, if w == Watch::ForDry { 1 } else { 4 });
    }
}
tt_composition::handlers! {
    finish;
    read => demo_monitor::read(&mut Port, Watch::ForDry);
    other => demo_monitor::read(&mut Port, Watch::ForWet);
    dry => demo_monitor::notify(&mut Port, Watch::ForDry);
    wet => demo_monitor::notify(&mut Port, Watch::ForWet);
}
const HELLO: u16 = 0;
const DEPTH: usize = 3;
const TIMER: bool = true;
type Dispatch = Events<Handlers<4>, DEPTH, 3, true>;
struct Driver {
    events: Dispatch,
    input: Input,
    level: u32,
    ticks: u16,
}
impl Driver {
    fn new() -> Self {
        Self {
            events: Dispatch::new(Handlers([None, Some(read), Some(dry), Some(wet)])),
            level: 0,
            ticks: 0,
            input: Input::default(),
        }
    }
}
impl Routes for Driver {
    type Key = Op;
    fn receive(&mut self, c: Context) -> Action {
        while let Some((k, x)) = self.input.next(&mut *c.read) {
            if k == MOISTURE {
                self.level = x
            }
        }
        Action::Run(0, 0)
    }
    fn tick(&mut self, _: usize) -> Action {
        self.ticks += 1;
        if self.ticks == if cfg!(target_arch = "arm") { 5000 } else { 10 } {
            self.ticks = 0;
            if self.events.current() == 0 {
                return activation(0, self.events.post(1));
            }
        }
        Action::Run(0, 0)
    }
    fn service(&mut self, _: Context, op: Op, v: u32) -> Action {
        use Op::*;
        let active = self.events.current();
        match op {
            Bind if matches!((active, v), (2, 4) | (3, 1)) => {
                self.events
                    .bind(1, Some(if v == 1 { read } else { other }))
                    .unwrap();
                Action::Run(0, 0)
            }
            Post if active == 1 && matches!(v, 2 | 3) => {
                activation(0, self.events.post(v as usize))
            }
            Done if active != 0 => Action::Return(self.events.complete().unwrap()),
            Level if active == 1 => Action::Run(0, self.level),
            Bind | Post | Done | Level => Action::Run(0, u32::MAX),
        }
    }
}
tt_startup::install!(crate::Driver);
