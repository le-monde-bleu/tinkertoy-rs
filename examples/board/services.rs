//! Service policy. Raw I/O, saved-frame access and pointer conversion are private to machine.
#![forbid(unsafe_code)]
use super::{
    applications::*, frame, idle, machine, output, stack_tops, Schedule, ACTUATOR, MONITOR, ROLE,
};
#[cfg(not(route_fixed))]
use tinkertoy_rs::events::Registry;
use tinkertoy_rs::{runtime::*, task::*, wire::*};
pub(crate) struct Device {
    scheduler: Schedule,
    #[cfg(not(route_fixed))]
    handlers: Registry<4>,
    ticks: u16,
    level: u32,
    gate: Gate,
    buf: [u8; 8],
    pos: usize,
}
impl Device {
    #[inline]
    fn lookup(&self, id: Id) -> Option<usize> {
        #[cfg(route_fixed)]
        {
            entries().get(id.0 as usize).copied()
        }
        #[cfg(not(route_fixed))]
        {
            self.handlers.lookup(id)
        }
    }
    pub(crate) fn start(&self, id: Id, top: usize) -> usize {
        frame(top, self.lookup(id).unwrap())
    }
    pub(crate) fn post(&mut self, id: Id, sp: usize) -> usize {
        let Some(entry) = self.lookup(id) else {
            return sp;
        };
        self.post_bound(id, entry, sp)
    }
    fn post_bound(&mut self, id: Id, entry: usize, sp: usize) -> usize {
        match self.scheduler.post(id, sp) {
            Ok(Some(event)) if event == id => frame(sp, entry),
            Ok(Some(event)) => self.start(event, sp),
            Ok(None) => sp,
            Err(_) => {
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
                    && self.handlers.register(Id(a as u8), b as usize).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            #[cfg(any(route_fixed, route_replace))]
            Request::Service(12) => f.reply(u32::MAX),
            #[cfg(not(any(route_fixed, route_replace)))]
            Request::Service(12) => {
                let ok = a < 4
                    && self
                        .handlers
                        .unregister(Id(a as u8), |id| self.scheduler.busy(id))
                        .is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            Request::Service(1) => {
                let Some(id) = Id::service(a) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                let Some(entry) = self.lookup(id) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                f.reply(0);
                return self.post_bound(id, entry, sp);
            }
            Request::Service(2) => {
                let (parent, next) = self.scheduler.complete().unwrap();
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
        w.threads[id].stack.save(sp);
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
        w.threads[w.current()].stack.sp()
    }
}

pub(crate) fn make_gateway() -> Gateway {
    let tops = stack_tops();
    let threads = core::array::from_fn(|id| {
        let top = tops[id];
        let build = Chain(
            |mut t: Thread| {
                t.stack.save(top);
                Ok::<_, ()>(t)
            },
            |mut t: Thread| {
                t.stack.save(frame(
                    t.stack.sp(),
                    if id == 0 {
                        idle as usize
                    } else {
                        translator as usize
                    },
                ));
                Ok(t)
            },
        );
        build
            .init(Task {
                stack: Dedicated::default(),
                properties: (),
                io: Receive::default(),
            })
            .unwrap()
    });
    Gateway(Workers::new(threads))
}
pub(super) fn entries() -> [usize; 4] {
    if ROLE == MONITOR {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    } else {
        [idle as usize, open as usize, alert as usize, close as usize]
    }
}
pub(crate) fn make_device() -> Device {
    machine::require(stack_tops()[0] == machine::bottom() + super::STACK);
    Device {
        scheduler: Schedule::new(),
        #[cfg(not(route_fixed))]
        handlers: Registry::new(entries()),
        ticks: 0,
        // In SVC test images let idle issue its self-test before the first dry report.
        level: if cfg!(route_test) && ROLE == MONITOR {
            40
        } else {
            ROLE as u32
        },
        gate: Gate::default(),
        buf: [0; 8],
        pos: 0,
    }
}
