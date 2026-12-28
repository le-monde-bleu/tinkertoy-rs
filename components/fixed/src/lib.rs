#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    modules::{Scheduler, Tasks},
    scheduler::{assembly::*, State},
};
/// Fixed stack descriptors. Like the host Controller, offsets model stacks;
/// board memory and context setup remain the machine layer's responsibility.
pub struct Fixed<S> {
    sched: S,
    sp: [Option<usize>; 2],
}
impl<S: Scheduler> Fixed<S> {
    fn create(&mut self, id: usize) {
        assert!(self.sp[id].is_none());
        assert!(self.sched.send(Create(id, 1 + id * 2)).is_ok());
        self.sp[id] = Some(id * 64);
    }
}
impl<S: Scheduler> Tasks for Fixed<S> {
    fn boot() -> Self {
        let mut t = Self {
            sched: S::empty(),
            sp: [None; 2],
        };
        t.create(0);
        t.create(1);
        assert!(matches!(t.running(), 1));
        t
    }
    fn suspend(&mut self) {
        assert!(matches!(self.sched.send(Block), Ok(Some(0))))
    }
    fn resume(&mut self) {
        assert!(matches!(self.sched.send(Wake(1)), Ok(Some(1))))
    }
    fn replace(&mut self) {
        assert!(matches!(self.running(), 1));
        assert!(self.sched.send(Terminate).is_ok());
        assert!(matches!(self.sched.state(1), Some(State::Vacant)));
        self.sp[1] = None;
        self.create(1)
    }
    fn running(&self) -> usize {
        let id = self.sched.current().unwrap();
        assert!(self.sp[id].is_some());
        id
    }
}
