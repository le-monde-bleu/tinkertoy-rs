use super::*;
use tinkertoy_rs::{events::Registry, runtime::Id};
#[cfg(monitor)]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(actuator)]
type Schedule = tinkertoy_rs::runtime::Valve;
const SENSOR: bool = cfg!(monitor);
fn finish_event() -> ! {
    call(2, 0, 0);
    fatal()
}
fn send_packet(bytes: &[u8]) -> bool {
    emit(bytes);
    true
}
#[path = "../bindings/events.rs"]
mod events;
use events::*;
pub struct State {
    tasks: Schedule,
    handlers: Registry<4>,
    level: u32,
    gate: Gate,
    ticks: u16,
    buf: [u8; 8],
    pos: usize,
}
impl State {
    pub fn new() -> (Self, usize) {
        let entries = entries(SENSOR, idle as usize);
        write(&message((!SENSOR) as u16, (top(0) - SIZE) as u32));
        (
            Self {
                tasks: Schedule::new(),
                handlers: Registry::new(entries),
                level: (!SENSOR) as u32,
                gate: Gate::default(),
                ticks: 0,
                buf: [0; 8],
                pos: 0,
            },
            frame(top(0), idle as usize),
        )
    }
    pub fn current(&self) -> usize {
        0
    }
    fn post(&mut self, sp: usize, id: Id) -> usize {
        match self.tasks.post(id, sp).unwrap() {
            Some(k) => frame(sp, self.handlers.lookup(k).unwrap()),
            None => sp,
        }
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        self.ticks += 1;
        // 10 PIT ticks at 100 Hz for the emulation run.
        if SENSOR && self.ticks == 10 {
            self.ticks = 0;
            if !self.tasks.busy(Id(1)) {
                return self.post(sp, Id(1));
            }
        }
        sp
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        while let Some(byte) = Com.read() {
            self.buf[self.pos] = byte;
            self.pos += 1;
            if self.pos == 8 {
                self.pos = 0;
                if let Some(id) = incoming(SENSOR, self.buf, &mut self.level) {
                    let next = self.post(sp, Id(id));
                    if next != sp {
                        return next;
                    }
                }
            }
        }
        sp
    }
    pub fn service(&mut self, sp: usize, r: Request) -> usize {
        let result = match r.code {
            0 if SENSOR && r.a == 1 && [reader as usize, reader_wet as usize].contains(&r.b) => {
                self.handlers.register(Id(1), r.b).unwrap();
                0
            }
            1 if (1..=3).contains(&r.a) => {
                reply(sp, 0);
                return self.post(sp, Id(r.a as u8));
            }
            2 => {
                let (parent, next) = self.tasks.complete().unwrap();
                return match next {
                    None => parent,
                    Some(id) => frame(parent, self.handlers.lookup(id).unwrap()),
                };
            }
            3 => self.level,
            6 | 7 if !SENSOR => self.gate.set(r.code == 6) as u32,
            _ => u32::MAX,
        };
        reply(sp, result);
        sp
    }
}
