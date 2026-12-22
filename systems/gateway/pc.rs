#![forbid(unsafe_code)]
use super::*;
use tt_execution::runtime::{Thread, Workers};
use tt_task::task::Dedicated;
fn send_packet(bytes: &[u8]) -> bool {
    emit(bytes);
    true
}
fn receive_packet(buf: &mut [u8; 32]) -> bool {
    require(call(3, buf.as_mut_ptr() as usize, buf.len()) == 32);
    true
}
#[path = "../../bindings/gateway.rs"]
mod gateway_app;
use gateway_app::translator;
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
        require(self.0.block(r.a, r.b) == Some(id));
        self.drain()
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        let id = self.current();
        self.0.threads[id].stack.sp = sp;
        self.drain()
    }
    fn drain(&mut self) -> usize {
        while self.0.pending() && Com.ready() {
            if let Some(id) = receive_bytes(&mut self.0) {
                let t = &self.0.threads[id];
                reply(t.stack.sp, t.io.done as u32);
            }
        }
        // Re-enable receive interrupts as soon as a new buffer is posted.
        Com.rx_irq(self.0.pending());
        self.0.threads[self.current()].stack.sp
    }
}
