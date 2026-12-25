#![forbid(unsafe_code)]
pub(super) use crate::events::State;
use crate::machine::*;
use tinkertoy_rs::{runtime::Id, wire::message};
impl State {
    pub(super) fn new() -> (Self, usize) {
        write(&message(cfg!(actuator) as u16, (top(0) - SIZE) as u32));
        (Self::create(), frame(top(0), idle as usize))
    }
    pub(super) fn current(&self) -> usize {
        0
    }
    fn post(&mut self, sp: usize, id: Id) -> usize {
        match self.domain.post(id, sp).unwrap() {
            Some(pc) => frame(sp, pc),
            None => sp,
        }
    }
    pub(super) fn tick(&mut self, sp: usize) -> usize {
        #[cfg(monitor)]
        if self.due(10) && !self.domain.busy(Id(1)) {
            return self.post(sp, Id(1));
        }
        sp
    }
    pub(super) fn receive(&mut self, sp: usize) -> usize {
        while let Some(byte) = read_byte() {
            if let Some(id) = self.byte(byte) {
                let next = self.post(sp, id);
                if next != sp {
                    return next;
                }
            }
        }
        sp
    }
    pub(super) fn service(&mut self, sp: usize, r: Request) -> usize {
        let result = match r.code {
            #[cfg(monitor)]
            0 if r.a == 1
                && [
                    crate::events::reader as usize,
                    crate::events::reader_wet as usize,
                ]
                .contains(&r.b) =>
            {
                self.domain.register(Id(1), r.b).unwrap();
                0
            }
            1 if (1..=3).contains(&r.a) => {
                reply(sp, 0);
                return self.post(sp, Id(r.a as u8));
            }
            2 => {
                let (parent, next) = self.domain.complete().unwrap();
                return match next {
                    Some(pc) => frame(parent, pc),
                    None if cfg!(actuator) => self.receive(parent),
                    None => parent,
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
