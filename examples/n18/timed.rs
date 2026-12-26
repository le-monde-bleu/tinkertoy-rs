//! Nine-task external kernel. Timer selects a worker above the legacy mask.
#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Callers::*, Request::*, *};

const N: usize = 9;
pub struct System;
pub struct Policy(usize);
pub struct Hook;
fn report(io: &mut dyn Services) -> ! {
    io.invoke(17, 0);
    panic!("unexpected second dispatch")
}
impl tt_dispatch::System for System {
    type Map = Policy;
    type Hook = Hook;
    const TIMER: bool = true;
    const TASKS: &'static [Task] = &{
        let mut tasks = [Task {
            entry: Some(report),
            priority: 1,
            ready: true,
            stack: 512,
        }; N];
        tasks[0] = Task {
            entry: None,
            priority: 0,
            ready: true,
            stack: 640,
        };
        tasks
    };
    const TABLE: &'static [Binding] = &[
        Binding::new(Tick, All, Choose),
        Binding::new(Service(17), Tasks(&[1, 2, 3, 4, 5, 6, 7, 8]), Park),
        Binding(Service(18), 1, Local),
    ];
    fn init() -> (Policy, Hook) {
        (Policy(N - 1), Hook)
    }
    fn start(io: &mut impl Input) -> ! {
        for id in (1..N).rev() {
            while io.invoke(18, 0) >= id as u32 {
                core::hint::spin_loop()
            }
            io.send(id as u8);
        }
        io.send(0xee);
        loop {
            core::hint::spin_loop()
        }
    }
}
impl Mapper<Context<{ bytes(N) }>> for Policy {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context<{ bytes(N) }>) -> usize {
        match r {
            Tick if c.caller() == 0 => return (0..N).rev().find(|&i| c.is_ready(i)).unwrap(),
            Tick => return c.caller(),
            Service(17) => {
                assert_eq!(c.caller(), self.0);
                self.0 -= 1;
            }
            Service(18) => c.reply(self.0 as u32),
            _ => unreachable!(),
        }
        0
    }
}
impl Injector<Policy, usize> for Hook {
    fn inject(&mut self, _: &mut Policy, _: usize, _: &mut usize) {}
}
