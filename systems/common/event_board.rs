use crate::events::State;
use tinkertoy_rs::{identity::PostError, runtime::Id, task::*};
#[allow(dead_code)]
#[path = "../../platforms/arm/board/machine.rs"]
mod machine;
pub(super) use machine::frame;
const ROLE: u8 = cfg!(actuator) as u8;
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const GATEWAY: u8 = 2;
const THERMAL: u8 = 15;
const COUNT: usize = 1;
const STACK: usize = 1024;
const STRIDE: usize = STACK + tinkertoy_rs::heap::HEADER;

pub(crate) fn call(id: u32, a: usize, b: usize) -> u32 {
    machine::service(id, [a, b, 0])
}
pub(crate) fn emit(bytes: &[u8]) -> bool {
    call(4, bytes.as_ptr() as usize, bytes.len()) == bytes.len() as u32
}
pub(crate) extern "C" fn idle() -> ! {
    loop {
        machine::wait()
    }
}
extern "C" fn exit() -> ! {
    finish()
}
pub(crate) fn finish() -> ! {
    call(2, 0, 0);
    machine::halt()
}
#[inline(always)]
pub(super) fn initial() -> usize {
    let top = machine::stack_tops()[0];
    machine::require(top == machine::bottom() + STACK);
    frame(top, idle as usize)
}
fn dispatch(sp: usize, outcome: Result<Option<usize>, PostError>) -> usize {
    match outcome {
        Ok(Some(entry)) => frame(sp, entry),
        Err(PostError::Full) => {
            machine::full();
            sp
        }
        _ => sp,
    }
}
impl State {
    #[inline(always)]
    pub(super) fn post(&mut self, id: Id, sp: usize) -> usize {
        dispatch(sp, self.domain.try_post(id, sp))
    }
}
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let [_, a, b, _] = f.args;
        #[cfg(route_fixed)]
        let _ = b;
        match r {
            #[cfg(monitor)]
            Request::Tick if self.due(5000) => return self.post(Id(1), sp),
            Request::Tick => {}
            Request::Receive => {
                while let Some(byte) = machine::read_byte() {
                    if let Some(id) = self.byte(byte) {
                        let next = self.post(id, sp);
                        if next != sp {
                            return next;
                        }
                    }
                }
            }
            #[cfg(not(route_fixed))]
            Request::Service(0) => {
                let entry = b as usize;
                let allowed = crate::events::allowed(entry);
                let ok = a < 4 && allowed && self.domain.register(Id(a as u8), entry).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            #[cfg(not(any(route_fixed, route_replace)))]
            Request::Service(12) => {
                let ok = a < 4 && self.domain.unregister(Id(a as u8)).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            Request::Service(1) => {
                let Some(id) = Id::service(a) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                let outcome = self.domain.try_post(id, sp);
                f.reply(if matches!(outcome, Err(PostError::Missing)) {
                    u32::MAX
                } else {
                    0
                });
                return dispatch(sp, outcome);
            }
            Request::Service(2) => {
                let (parent, next) = self.domain.complete_id().unwrap();
                // Defer sibling frame creation until the exception port releases f.
                return parent | next.map_or(0, |id| id.0 as usize);
            }
            Request::Service(3) => f.reply(self.level),
            #[cfg(actuator)]
            Request::Service(n @ (6 | 7)) => f.reply(self.gate.set(n == 6) as u32),
            _ => machine::output(r, f),
        }
        sp
    }
}
