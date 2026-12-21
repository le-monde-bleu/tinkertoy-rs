#![forbid(unsafe_code)]
use super::*;
use tinkertoy_rs::{events::Registry, runtime::Id};
#[cfg(monitor)]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(actuator)]
type Schedule = tinkertoy_rs::runtime::Valve;
const SENSOR: bool = cfg!(monitor);
fn complete() -> ! {
    call(2, 0, 0);
    fatal()
}
extern "C" fn reader() -> ! {
    sample(Watch::ForDry)
}
extern "C" fn reader_wet() -> ! {
    sample(Watch::ForWet)
}
fn sample(w: Watch) -> ! {
    if let Some(k) = w.sample(call(3, 0, 0)) {
        call(1, if k == DRY { 2 } else { 3 }, 0);
    }
    complete()
}
extern "C" fn dry() -> ! {
    notify(DRY, reader_wet as usize)
}
extern "C" fn wet() -> ! {
    notify(WET, reader as usize)
}
fn notify(k: u16, handler: usize) -> ! {
    emit(&message(k, 0));
    require(call(0, 1, handler) == 0);
    complete()
}
extern "C" fn open() -> ! {
    if call(3, 0, 0) == 0 {
        call(1, 2, 0);
    } else {
        call(6, 0, 0);
    }
    complete()
}
extern "C" fn alert() -> ! {
    emit(&message(EMPTY, 0));
    complete()
}
extern "C" fn close() -> ! {
    if call(7, 0, 0) != 0 {
        emit(&message(ACK, 0))
    }
    complete()
}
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
        let entries = if SENSOR {
            [idle as usize, reader as usize, dry as usize, wet as usize]
        } else {
            [idle as usize, open as usize, alert as usize, close as usize]
        };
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
        while let Some(byte) = read_byte() {
            self.buf[self.pos] = byte;
            self.pos += 1;
            if self.pos == 8 {
                self.pos = 0;
                match decode(self.buf) {
                    Some((MOISTURE, v)) if SENSOR => self.level = v,
                    Some((WATER, v)) if !SENSOR => self.level = v,
                    Some((k @ (DRY | WET), _)) if !SENSOR => {
                        let next = self.post(sp, Id(if k == DRY { 1 } else { 3 }));
                        if next != sp {
                            return next;
                        }
                    }
                    _ => {}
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
