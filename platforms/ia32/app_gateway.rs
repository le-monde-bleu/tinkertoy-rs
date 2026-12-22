#![forbid(unsafe_code)]
use super::*;
use tinkertoy_rs::{
    runtime::{Thread, Workers},
    task::Dedicated,
};
extern "C" fn translator() -> ! {
    let mut buf = [0; 32];
    let mut out = [0; 64];
    loop {
        require(call(3, buf.as_mut_ptr() as usize, 32) == 32);
        #[cfg(app_gateway)]
        let n = <application::App as tinkertoy_rs::app::Gateway>::handle(&buf, &mut out);
        #[cfg(not(app_gateway))]
        let n = translate(&buf, &mut out);
        if let Some(n) = n.filter(|n| *n <= out.len()) {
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
        let first = workers.current_sp();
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
        self.0.save_current(sp);
        require(self.0.block(r.a, r.b) == Some(id));
        self.drain()
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        self.0.save_current(sp);
        self.drain()
    }
    fn drain(&mut self) -> usize {
        while self.0.pending() && rx_ready() {
            if let Some(id) = receive_bytes(&mut self.0) {
                let (sp, len) = self.0.completion(id).unwrap();
                reply(sp, len as u32);
            }
        }
        // Re-enable receive interrupts as soon as a new buffer is posted.
        arm_rx(self.0.pending());
        self.0.current_sp()
    }
}
