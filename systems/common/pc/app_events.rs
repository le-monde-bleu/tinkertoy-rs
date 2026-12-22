use super::*;
use crate::{Control, Dispatch, ROLE};
use tt_execution::composition::{Controller, Dispatcher};
use tt_execution::runtime::Id;
fn finish_event() -> ! {
    call(2, 0, 0);
    fatal()
}
fn send_packet(bytes: &[u8]) -> bool {
    emit(bytes);
    true
}
// A standalone event image supplies its own safe service bindings.
#[cfg(all(event_image, not(any(monitor, actuator))))]
mod events {
    #![forbid(unsafe_code)]
    include!(concat!(env!("CARGO_MANIFEST_DIR"), "/bindings.rs"));
}
#[cfg(monitor)]
#[path = "../../../bindings/monitor.rs"]
mod events;
#[cfg(actuator)]
#[path = "../../../bindings/actuator.rs"]
mod events;
#[cfg(event_image)]
use events::*;
pub struct State {
    tasks: Control,
    level: u32,
    #[cfg(actuator)]
    gate: Gate,
    ticks: u16,
    buf: [u8; 8],
    pos: usize,
}
impl State {
    pub fn new() -> (Self, usize) {
        let entries = entries(idle as usize);
        write(&message(ROLE as u16, (top(0) - SIZE) as u32));
        (
            Self {
                tasks: Control::new(entries),
                level: ROLE as u32,
                #[cfg(actuator)]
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
        match Dispatch::post(&mut self.tasks, id, sp) {
            Ok(Some(entry)) => frame(sp, entry),
            _ => sp,
        }
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        self.ticks += 1;
        // 10 PIT ticks at 100 Hz for the emulation run.
        if cfg!(monitor) && self.ticks == 10 {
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
                if let Some(id) = incoming(self.buf, &mut self.level) {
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
            #[cfg(monitor)]
            0 if r.a == 1 && [reader as usize, reader_wet as usize].contains(&r.b) => {
                self.tasks.replace(Id(1), r.b).unwrap();
                0
            }
            1 if (1..=3).contains(&r.a) => {
                match Dispatch::post(&mut self.tasks, Id(r.a as u8), sp) {
                    Ok(entry) => {
                        reply(sp, 0);
                        return entry.map_or(sp, |e| frame(sp, e));
                    }
                    Err(_) => u32::MAX,
                }
            }
            2 => {
                let (parent, next) = self.tasks.complete().unwrap();
                return match next {
                    None => parent,
                    Some(id) => frame(parent, Dispatch::resume(&self.tasks, id)),
                };
            }
            3 => self.level,
            #[cfg(actuator)]
            6 | 7 => self.gate.set(r.code == 6) as u32,
            _ => u32::MAX,
        };
        reply(sp, result);
        sp
    }
}
