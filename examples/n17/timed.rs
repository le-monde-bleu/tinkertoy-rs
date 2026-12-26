//! Independent consumer. Each enabled channel starts ready, is selected on
//! a real timer interrupt and permanently parks after reporting its own tag.
#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Request::*, *};
const N: usize = if cfg!(feature = "seven") { 7 } else { 5 };
const ALL: u8 = (1 << N) - 1;
fn report<const ID: u32>(io: &mut dyn Services) -> ! {
    io.invoke(17, ID);
    panic!("parked channel resumed");
}
const fn channel(entry: fn(&mut dyn Services) -> !, priority: u8) -> Task {
    Task {
        entry: Some(entry),
        priority,
        ready: true,
        stack: 640,
    }
}
const TASKS: [Task; 7] = [
    Task {
        entry: None,
        priority: 0,
        ready: true,
        stack: 1024,
    },
    channel(report::<1>, 3),
    channel(report::<2>, 1),
    channel(report::<3>, 4),
    channel(report::<4>, 2),
    channel(report::<5>, 6),
    channel(report::<6>, 5),
];
const fn select() -> [Task; N] {
    let mut a = [TASKS[0]; N];
    let mut i = 1;
    while i < N {
        a[i] = TASKS[i];
        i += 1;
    }
    a
}
pub struct System;
pub struct State {
    answers: [u8; N],
    used: usize,
}
pub struct Hook;
impl Injector<State, usize> for Hook {
    fn inject(&mut self, _: &mut State, _: usize, _: &mut usize) {}
}
impl Mapper<Context> for State {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context) -> usize {
        match r {
            Tick if c.caller() == 0 => {
                return (0..N)
                    .filter(|&i| c.is_ready(i))
                    .max_by_key(|&i| TASKS[i].priority)
                    .unwrap()
            }
            Tick => return c.caller(),
            Service(17) => {
                assert_eq!(c.argument(0).unwrap() as usize, c.caller());
                self.answers[self.used] = c.caller() as u8;
                self.used += 1;
            }
            Service(18) => c.reply(self.answers[c.argument(0).unwrap() as usize] as u32),
            _ => unreachable!(),
        }
        0
    }
}
impl tt_dispatch::System for System {
    type Map = State;
    type Hook = Hook;
    const TIMER: bool = true;
    const TASKS: &'static [Task] = &select();
    const TABLE: &'static [Binding] = &[
        Binding(Tick, ALL, Choose),
        Binding(Service(17), ALL ^ 1, Park),
        Binding(Service(18), 1, Local),
    ];
    fn init() -> (State, Hook) {
        (
            State {
                answers: [0; N],
                used: 0,
            },
            Hook,
        )
    }
    fn start(io: &mut impl Input) -> ! {
        for i in 0..N - 1 {
            loop {
                let id = io.invoke(18, i as u32);
                if id != 0 {
                    io.send(id as u8);
                    break;
                }
            }
        }
        io.send(0xee);
        loop {
            core::hint::spin_loop()
        }
    }
}
