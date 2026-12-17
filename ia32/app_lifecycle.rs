use super::*;
use tinkertoy_rs::{
    controller::Controller,
    memory::{Allocator, Constant, FreeList},
    task::X86Call,
};
pub struct State(Controller<FreeList<4>, Constant<16>, 4, 4, true>);
fn bottom() -> usize {
    top(0) - SIZE
}
extern "C" fn parent() -> ! {
    assert_eq!(service(8, [SIZE, 3, 0]), u32::MAX);
    for _ in 0..6 {
        let id = service(8, [SIZE, 3, child as usize]);
        assert_eq!(id, 1);
        emit(&core::hint::black_box(*b"parent "));
        assert_eq!(call(11, id as usize, 0), 1);
        emit(&core::hint::black_box(*b"exit\n"));
    }
    emit(&core::hint::black_box(*b"PASS\n"));
    idle()
}
extern "C" fn child() -> ! {
    let guard = core::hint::black_box([0x55; 16]);
    emit(&core::hint::black_box(*b"start "));
    call(10, 0, 0);
    assert_eq!(core::hint::black_box(guard), [0x55; 16]);
    emit(&core::hint::black_box(*b"resume "));
    call(2, 0, 0);
    panic!()
}
impl State {
    pub fn new() -> (Self, usize) {
        let mut s = Self(Controller::new(
            Allocator::new(FreeList::new(SIZE * COUNT)),
            2,
        ));
        let sp = frame(top(0), parent as usize);
        s.0.create(SIZE, 1, |_| Some(sp - bottom())).unwrap();
        (s, sp)
    }
    pub fn current(&self) -> usize {
        self.0.current().unwrap()
    }
    pub fn tick(&mut self, sp: usize) -> usize {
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
                let mut call = X86Call {
                    frame: unsafe { &mut *(sp as *mut X86Frame) },
                    args: &args,
                };
                let _ = self.0.create_from(&mut call, |block, entry| {
                    if entry != child as usize as u32 {
                        return None;
                    }
                    Some(frame(bottom() + block.offset() + SIZE, entry as usize) - bottom())
                });
            }
            2 if id != 0 => self.0.kill(id).unwrap(),
            9 => self.0.yield_now(),
            10 if id != 0 => self.0.block().unwrap(),
            11 => reply(sp, self.0.wake(r.a).is_ok() as u32),
            _ => reply(sp, u32::MAX),
        }
        bottom() + self.0.get(self.current()).unwrap().stack.sp
    }
}
