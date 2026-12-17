use super::*;
use tinkertoy_rs::{
    runtime::{Thread, Workers},
    task::Dedicated,
};
extern "C" fn translator() -> ! {
    let mut buf = [0; 32];
    let mut out = [0; 64];
    loop {
        assert_eq!(call(3, buf.as_mut_ptr() as usize, 32), 32);
        if let Some(n) = translate(&buf, &mut out) {
            emit(&out[..n])
        }
    }
}
pub struct State(Workers);
impl State {
    pub fn new() -> (Self, usize) {
        let workers = Workers::new(core::array::from_fn(|id| {
            let entry = if id == 0 {
                idle as usize
            } else {
                translator as usize
            };
            Thread {
                stack: Dedicated {
                    sp: frame(top(id), entry),
                },
                properties: (),
                io: Default::default(),
            }
        }));
        let first = workers.threads[workers.current()].stack.sp;
        (Self(workers), first)
    }
    pub fn current(&self) -> usize {
        self.0.current()
    }
    pub fn tick(&mut self, sp: usize) -> usize {
        sp
    }
    pub fn service(&mut self, sp: usize, r: Request) -> usize {
        let id = self.current();
        if id == 0 || r.code != 3 || r.b != 32 || !region(sp, id, r.a, r.b) {
            reply(sp, u32::MAX);
            return sp;
        }
        self.0.threads[id].stack.sp = sp;
        assert_eq!(self.0.block(r.a, r.b), Some(id));
        self.drain()
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        let id = self.current();
        self.0.threads[id].stack.sp = sp;
        self.drain()
    }
    fn drain(&mut self) -> usize {
        while self.0.pending() && input(0x3fd) & 1 != 0 {
            let b = input(0x3f8);
            if let Some(id) = self.0.byte(b, |p, v| unsafe { (p as *mut u8).write(v) }) {
                let t = &self.0.threads[id];
                reply(t.stack.sp, t.io.done as u32);
            }
        }
        // Re-enable receive interrupts as soon as a new buffer is posted.
        out(0x3f9, self.0.pending() as u8);
        self.0.threads[self.current()].stack.sp
    }
}
