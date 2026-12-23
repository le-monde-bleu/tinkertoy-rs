#![forbid(unsafe_code)]
use super::*;
#[cfg(not(route_fixed))]
use tinkertoy_rs::events::Registry;
use tinkertoy_rs::runtime::Id;
#[cfg(monitor)]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(actuator)]
type Schedule = tinkertoy_rs::runtime::Valve;
#[cfg(thermal)]
type Schedule = urgent::Urgent;
#[cfg(thermal)]
#[path = "../shared/thermal.rs"]
mod thermal;
const SENSOR: bool = cfg!(monitor);
fn complete() -> ! {
    call(2, 0, 0);
    fatal()
}

#[cfg(not(thermal))]
#[allow(dead_code)]
#[path = "../shared/callbacks.rs"]
mod callbacks;
fn emit(bytes: &[u8]) -> bool {
    super::emit(bytes);
    true
}
#[cfg(not(thermal))]
extern "C" fn reader() -> ! {
    callbacks::read(Watch::ForDry);
    complete()
}
#[cfg(not(thermal))]
extern "C" fn reader_wet() -> ! {
    callbacks::read(Watch::ForWet);
    complete()
}
#[cfg(not(thermal))]
extern "C" fn dry() -> ! {
    callbacks::notify(Watch::ForDry);
    complete()
}
#[cfg(not(thermal))]
extern "C" fn wet() -> ! {
    callbacks::notify(Watch::ForWet);
    complete()
}
#[cfg(not(thermal))]
extern "C" fn open() -> ! {
    callbacks::open();
    complete()
}
#[cfg(not(thermal))]
extern "C" fn close() -> ! {
    callbacks::close();
    complete()
}
#[cfg(not(thermal))]
extern "C" fn alert() -> ! {
    callbacks::alert();
    complete()
}
#[cfg(route_fixed)]
type Table = tinkertoy_rs::identity::Fixed<fn() -> [usize; 4]>;
#[cfg(route_replace)]
type Table = tinkertoy_rs::identity::Editable;
#[cfg(not(any(route_replace, route_fixed)))]
type Table = Registry<4>;
const _: () = assert!(!cfg!(route_fixed) || (!SENSOR && !cfg!(route_replace)));
fn entries() -> [usize; 4] {
    #[cfg(thermal)]
    return thermal::entries(idle as usize);
    #[cfg(not(thermal))]
    if SENSOR {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    } else {
        [idle as usize, open as usize, alert as usize, close as usize]
    }
}
pub struct State {
    events: tinkertoy_rs::identity::Domain<Schedule, Table>,
    level: u32,
    gate: Gate,
    ticks: u16,
    buf: [u8; 8],
    pos: usize,
}
impl State {
    pub fn new() -> (Self, usize) {
        #[cfg(route_fixed)]
        let table: Table = tinkertoy_rs::identity::Fixed(entries);
        #[cfg(route_replace)]
        let table = tinkertoy_rs::identity::Editable(Registry::new(entries()));
        #[cfg(not(any(route_fixed, route_replace)))]
        let table = Registry::new(entries());
        write(&message(
            if cfg!(thermal) { 15 } else { (!SENSOR) as u16 },
            (top(0) - SIZE) as u32,
        ));
        (
            Self {
                events: tinkertoy_rs::identity::Domain::bind(table),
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
        match self.events.post(id, sp).unwrap() {
            Some(k) => frame(sp, k),
            None => sp,
        }
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        self.ticks += 1;
        // 10 PIT ticks at 100 Hz for the emulation run.
        if SENSOR && self.ticks == 10 {
            self.ticks = 0;
            if !self.events.busy(Id(1)) {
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
                    #[cfg(thermal)]
                    Some((kind, value)) => {
                        if let Some(v) = application::sample(kind, value) {
                            if !(1..=3).any(|i| self.events.busy(Id(i))) {
                                self.level = v;
                                return self.post(sp, Id(1));
                            }
                        }
                    }
                    #[cfg(not(thermal))]
                    Some((WATER, v)) if !SENSOR => self.level = v,
                    #[cfg(not(thermal))]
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
            #[cfg(not(route_fixed))]
            0 if SENSOR && r.a == 1 && [reader as usize, reader_wet as usize].contains(&r.b) => {
                self.events.register(Id(1), r.b).unwrap();
                0
            }
            1 if (1..=3).contains(&r.a) => {
                reply(sp, 0);
                return self.post(sp, Id(r.a as u8));
            }
            2 => {
                let (parent, next) = self.events.complete().unwrap();
                return match next {
                    // COM1 may already hold the next command from the same burst.
                    // Resume draining after the cooperative handler releases its frame.
                    None if !SENSOR => self.receive(parent),
                    None => parent,
                    Some(id) => frame(parent, id),
                };
            }
            3 => self.level,
            6 | 7 if cfg!(actuator) => self.gate.set(r.code == 6) as u32,
            _ => u32::MAX,
        };
        reply(sp, result);
        sp
    }
}
