//! Shared-stack event service map and controller.
use super::*;
pub(crate) struct Device {
    scheduler: Schedule,
    handlers: Registry<4>,
    #[cfg(monitor)]
    ticks: u16,
    level: u32,
    #[cfg(actuator)]
    gate: Gate,
    buf: [u8; 8],
    pos: usize,
}
impl Device {
    pub(crate) fn start(&self, id: Id, top: usize) -> usize {
        frame(top, self.handlers.lookup(id).unwrap())
    }
    pub(crate) fn post(&mut self, id: Id, sp: usize) -> usize {
        let Some(entry) = self.handlers.lookup(id) else {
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
                console(b"FULL");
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
        match r {
            #[cfg(monitor)]
            Request::Tick => {
                // Compare before increment so the common path need not
                // narrow the sum to u16 before testing the period.
                if self.ticks == 5000 - 1 {
                    self.ticks = 0;
                    return self.post(Id(1), sp);
                }
                self.ticks += 1;
            }
            Request::Receive => {
                while let Some(byte) = DataPort.read() {
                    self.buf[self.pos] = byte;
                    self.pos += 1;
                    if self.pos == 8 {
                        self.pos = 0;
                        if let Some(id) = incoming(self.buf, &mut self.level) {
                            let next = self.post(Id(id), sp);
                            if next != sp {
                                return next;
                            }
                        }
                    }
                }
            }
            Request::Service(0) => {
                #[cfg(monitor)]
                let allowed = {
                    [
                        reader as usize,
                        reader_wet as usize,
                        dry as usize,
                        wet as usize,
                    ]
                };
                #[cfg(actuator)]
                let allowed = {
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
                let Some(entry) = self.handlers.lookup(id) else {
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
            #[cfg(actuator)]
            Request::Service(n @ (6 | 7)) => f.reply(self.gate.set(n == 6) as u32),
            _ => output(r, f),
        }
        sp
    }
}

pub(crate) fn make_device() -> Device {
    require(stack_tops()[0] == bottom() + STACK);
    let entries = entries(idle as usize);
    Device {
        scheduler: Schedule::new(),
        handlers: Registry::new(entries),
        #[cfg(monitor)]
        ticks: 0,
        level: ROLE as u32,
        #[cfg(actuator)]
        gate: Gate::default(),
        buf: [0; 8],
        pos: 0,
    }
}
