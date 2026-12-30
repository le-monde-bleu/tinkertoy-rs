#![no_std]
#![no_main]
#![forbid(unsafe_code)]
mod event_port;
use demo_actuator::{Gate, ValvePort};
use event_port::*;
use tt_composition::machine::{activation, Routes};
use tt_irrigation::protocol::*;
use tt_irrigation::Input;
use tt_modules::execution::{Events, Registry as Handlers};
use tt_startup::{Action, Context};
tt_composition::service_ids! {
    enum Op { Post = 17, Done = 18, Level = 19, Open = 22, Close = 23 }
}
impl ValvePort for Port {
    fn water(&self) -> u32 {
        call(Op::Level, 0)
    }
    fn set(&mut self, open: bool) -> bool {
        call(if open { Op::Open } else { Op::Close }, 0) == 1
    }
    fn alert(&mut self) {
        call(Op::Post, 2);
    }
    fn acknowledge(&mut self) {
        emit(ACK)
    }
    fn empty(&mut self) {
        emit(EMPTY)
    }
}
tt_composition::handlers! {
    finish;
    open => demo_actuator::open(&mut Port);
    close => demo_actuator::close(&mut Port);
    alert => demo_actuator::alert(&mut Port);
}
const HELLO: u16 = 1;
const DEPTH: usize = 1;
const TIMER: bool = false;
type Dispatch = Events<Handlers<4>, DEPTH, 3, false>;
struct Driver {
    events: Dispatch,
    input: Input,
    level: u32,
    gate: Gate,
}
impl Driver {
    // Keep the receive loop in the trap frame, including the Done fast path.
    #[inline(always)]
    fn drain(&mut self, read: &mut dyn FnMut() -> Option<u8>) -> Action {
        while let Some((k, x)) = self.input.next(&mut *read) {
            match k {
                WATER => self.level = x,
                DRY => return activation(0, self.events.post(1)),
                WET => return activation(0, self.events.post(3)),
                _ => {}
            }
        }
        Action::Run(0, 0)
    }
    fn new() -> Self {
        Self {
            events: Dispatch::new(Handlers([None, Some(open), Some(alert), Some(close)])),
            level: 1,
            gate: Gate::default(),
            input: Input::default(),
        }
    }
}
impl Routes for Driver {
    type Key = Op;
    fn receive(&mut self, c: Context) -> Action {
        self.drain(c.read)
    }
    fn service(&mut self, c: Context, op: Op, v: u32) -> Action {
        use Op::*;
        let active = self.events.current();
        match op {
            Post if active == 1 && v == 2 => activation(0, self.events.post(2)),
            Done if active != 0 => {
                let mut sibling = self.events.complete().unwrap();
                // A single IRQ may represent several frames. Reuse the departing frame.
                if sibling.is_none() {
                    if let Action::Enter(next) = self.drain(c.read) {
                        sibling = Some(next)
                    }
                }
                Action::Return(sibling)
            }
            Level if active == 1 => Action::Run(0, self.level),
            Open if active == 1 => Action::Run(0, self.gate.set(true) as u32),
            Close if active == 3 => Action::Run(0, self.gate.set(false) as u32),
            Post | Done | Level | Open | Close => Action::Run(0, u32::MAX),
        }
    }
}
tt_startup::install!(crate::Driver);
