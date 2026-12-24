#![forbid(unsafe_code)]
use super::*;
use tinkertoy_rs::task::X86Call;
#[cfg(not(dynamic))]
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
};
#[cfg(not(dynamic))]
pub struct State(Controller<FreeList<4>, Constant<16>, 4, 4, true>);
#[cfg(dynamic)]
pub struct State(policies::Tasks, u8);
fn bottom() -> usize {
    top(0) - SIZE
}
extern "C" fn parent() -> ! {
    require(service(8, [SIZE, 3, 0]) == u32::MAX);
    for _ in 0..6 {
        let id = service(8, [SIZE, 3, child as usize]);
        require(id == 1);
        emit(&core::hint::black_box(*b"parent "));
        require(call(11, id as usize, 0) == 1);
        emit(&core::hint::black_box(*b"exit\n"));
    }
    #[cfg(dynamic)]
    policies::batches();
    emit(&core::hint::black_box(*b"PASS\n"));
    idle()
}
extern "C" fn child() -> ! {
    let guard = core::hint::black_box([0x55; 16]);
    emit(&core::hint::black_box(*b"start "));
    call(10, 0, 0);
    require(core::hint::black_box(guard) == [0x55; 16]);
    emit(&core::hint::black_box(*b"resume "));
    call(2, 0, 0);
    fatal()
}
impl State {
    pub fn new() -> (Self, usize) {
        #[cfg(dynamic)]
        let mut s = Self(policies::controller(), 0);
        #[cfg(not(dynamic))]
        let mut s = Self(Controller::new(
            Allocator::new(FreeList::new(SIZE * COUNT)),
            2,
        ));
        s.0.create_at::<1>(SIZE, |b| {
            Some(frame(bottom() + b.offset() + SIZE, parent as usize) - bottom())
        })
        .unwrap();
        let sp = bottom() + s.0.activate().unwrap();
        (s, sp)
    }
    pub fn physical(&self) -> usize {
        self.0
            .get(self.current())
            .unwrap()
            .stack
            .allocation
            .offset()
            / SIZE
    }
    pub fn current(&self) -> usize {
        self.0.current().unwrap()
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        #[cfg(dynamic)]
        if self.1 != 0 {
            self.1 -= 1;
            require(self.current() == 0);
            self.0.save_current(sp - bottom()).unwrap();
            self.0.tick();
            // Tick one keeps the parent. Tick two expires its quantum.
            require((self.current() == 0) == (self.1 != 0));
            return bottom() + self.0.activate().unwrap();
        }
        sp
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        sp
    }
    pub fn service(&mut self, sp: usize, r: Request) -> usize {
        let id = self.current();
        self.0.save_current(sp - bottom()).unwrap();
        match r.code {
            8 if r.a == SIZE => {
                let args = [r.a as u32, r.b as u32, r.c as u32];
                // The adapter consumes EAX and the decoded words only.
                let mut regs = X86Frame {
                    eax: r.code,
                    ..Default::default()
                };
                let mut call = X86Call {
                    frame: &mut regs,
                    args: &args,
                };
                let _ = self.0.create_from(&mut call, |block, entry| {
                    #[cfg(dynamic)]
                    let worker = entry == policies::worker as usize as u32;
                    #[cfg(not(dynamic))]
                    let worker = false;
                    if !worker && entry != child as usize as u32 {
                        return None;
                    }
                    Some(frame(bottom() + block.offset() + SIZE, entry as usize) - bottom())
                });
                reply(sp, regs.eax);
            }
            #[cfg(dynamic)]
            12 => reply(sp, id as u32),
            #[cfg(dynamic)]
            13 if id == 0 => {
                policies::prepare(&mut self.0, r.a);
                self.1 = policies::SLICE;
                reply(sp, 1);
            }
            #[cfg(dynamic)]
            14 if id == 0 => reply(sp, self.1 as u32),
            #[cfg(dynamic)]
            15 if id == 0 => policies::complete(&mut self.0, r.a),
            2 if id != 0 => self.0.kill(id).unwrap(),
            9 => self.0.yield_now(),
            10 if id != 0 => self.0.block().unwrap(),
            11 => reply(sp, self.0.wake(r.a).is_ok() as u32),
            _ => reply(sp, u32::MAX),
        }
        bottom() + self.0.activate().unwrap()
    }
}
