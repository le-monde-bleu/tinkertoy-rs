//! Service policy. Raw I/O, saved-frame access and pointer conversion are private to machine.
#![forbid(unsafe_code)]
use super::{
    applications::*, frame, idle, machine, output, stack_tops, Schedule, ACTUATOR, MONITOR, ROLE,
};
#[cfg(not(route_fixed))]
use tinkertoy_rs::events::Registry;
use tinkertoy_rs::identity::{Domain, PostError};
use tinkertoy_rs::{runtime::*, task::*, wire::*};
#[path = "assembly.rs"]
mod assembly;
use assembly::Table;
#[allow(unused_imports)]
pub(crate) use assembly::{entries, make_device, make_gateway};
pub(crate) struct Device {
    events: Domain<Schedule, Table>,
    ticks: u16,
    level: u32,
    gate: Gate,
    buf: [u8; 8],
    pos: usize,
}
impl Device {
    pub(crate) fn start(&self, id: Id, top: usize) -> usize {
        frame(top, self.events.lookup(id).unwrap())
    }
    pub(crate) fn post(&mut self, id: Id, sp: usize) -> usize {
        let outcome = self.events.try_post(id, sp);
        Self::dispatch(outcome, sp)
    }
    fn dispatch(outcome: Result<Option<usize>, PostError>, sp: usize) -> usize {
        match outcome {
            Ok(Some(entry)) => frame(sp, entry),
            Ok(None) | Err(PostError::Missing) => sp,
            Err(PostError::Full) => {
                machine::full();
                sp
            }
        }
    }
}
impl Mapper<Frame> for Device {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let [_, a, b, _] = f.args;
        #[cfg(route_fixed)]
        let _ = b;
        match r {
            Request::Tick if ROLE == MONITOR => {
                // Compare before increment so the common path need not
                // narrow the sum to u16 before testing the period.
                if self.ticks == 5000 - 1 {
                    self.ticks = 0;
                    return self.post(Id(1), sp);
                }
                self.ticks += 1;
            }
            Request::Receive => {
                while let Some(byte) = machine::read_byte() {
                    self.buf[self.pos] = byte;
                    self.pos += 1;
                    if self.pos == 8 {
                        self.pos = 0;
                        match decode(self.buf) {
                            Some((MOISTURE, v)) if ROLE == MONITOR => self.level = v,
                            Some((WATER, v)) if ROLE == ACTUATOR => self.level = v,
                            Some((kind @ (DRY | WET), _)) if ROLE == ACTUATOR => {
                                let target = self.post(Id(if kind == DRY { 1 } else { 3 }), sp);
                                if target != sp {
                                    return target;
                                }
                            }
                            #[cfg(app_thermal)]
                            Some((kind, value)) => {
                                if let Some(v) = application::sample(kind, value) {
                                    if !(1..=3).any(|i| self.events.busy(Id(i))) {
                                        self.level = v;
                                        return self.post(Id(1), sp);
                                    }
                                }
                            }
                            _ => {}
                        }
                    }
                }
            }
            #[cfg(route_fixed)]
            Request::Service(0) => f.reply(u32::MAX),
            #[cfg(not(route_fixed))]
            Request::Service(0) if ROLE != super::GATEWAY => {
                let allowed = if ROLE == MONITOR {
                    [
                        reader as usize,
                        reader_wet as usize,
                        dry as usize,
                        wet as usize,
                    ]
                } else {
                    [
                        open as usize,
                        close as usize,
                        alert as usize,
                        alert as usize,
                    ]
                };
                let ok = a < 4
                    && allowed.contains(&(b as usize))
                    && self.events.register(Id(a as u8), b as usize).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            #[cfg(any(route_fixed, route_replace))]
            Request::Service(12) => f.reply(u32::MAX),
            #[cfg(not(any(route_fixed, route_replace)))]
            Request::Service(12) => {
                let ok = a < 4 && self.events.unregister(Id(a as u8)).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            Request::Service(1) => {
                let Some(id) = Id::service(a) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                let outcome = self.events.try_post(id, sp);
                f.reply(if matches!(outcome, Err(PostError::Missing)) {
                    u32::MAX
                } else {
                    0
                });
                return Self::dispatch(outcome, sp);
            }
            Request::Service(2) => {
                let (parent, next) = self.events.complete_id().unwrap();
                // Return a plan so a sibling never overwrites the live &mut Frame.
                return parent | next.map_or(0, |id| id.0 as usize);
            }
            Request::Service(3) => f.reply(self.level),
            Request::Service(n @ (6 | 7)) if ROLE == ACTUATOR => {
                f.reply(self.gate.set(n == 6) as u32)
            }
            _ => output(r, f),
        }
        sp
    }
}

pub(crate) struct Gateway(pub(crate) Workers);
impl Mapper<Frame> for Gateway {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let w = &mut self.0;
        let id = w.current();
        let sp = f as *mut Frame as usize;
        machine::require(machine::frame_valid(id, sp));
        w.save_current(sp);
        match r {
            Request::Service(3) => {
                let addr = f.args[1] as usize;
                let n = f.args[2] as usize;
                if machine::payload(id, sp, addr, n) && w.block(addr, n).is_some() {
                    // The result is committed only when the last byte arrives.
                    f.reply(0);
                } else {
                    f.reply(u32::MAX)
                }
            }
            Request::Receive => {}
            _ => output(r, f),
        }
        // Drain only while a receiver owns a buffer. Mask RX until a thread blocks.
        while let Some(receiver) = w.receiver() {
            if !machine::rx_ready() {
                break;
            }
            machine::drain(receiver, id, f);
        }
        machine::arm_rx(w.pending());
        w.current_sp()
    }
}
