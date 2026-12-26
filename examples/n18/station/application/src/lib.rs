//! One wake service for a whole range, independent of the service number space.
#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Callers::*, Request::*, *};

pub const N: usize = if cfg!(feature = "wide") {
    257
} else if cfg!(feature = "sixtyfive") {
    65
} else if cfg!(feature = "seventeen") {
    17
} else if cfg!(feature = "ten") {
    10
} else {
    9
};
pub const B: usize = bytes(N);
pub struct System;
pub struct Policy;
pub struct Hook;

fn worker(io: &mut dyn Services) -> ! {
    let id = io.invoke(18, 0);
    loop {
        assert_eq!(
            io.invoke(19, id),
            if id == N as u32 - 1 { id } else { DENIED }
        );
        assert_eq!(io.invoke(17, id), id);
        assert_eq!(io.invoke(18, 0), id);
    }
}

impl tt_dispatch::System for System {
    type Map = Policy;
    type Hook = Hook;
    const TASKS: &'static [Task] = &{
        let mut tasks = [Task {
            entry: Some(worker),
            stack: 512,
            priority: 1,
            ready: false,
        }; N];
        tasks[0] = Task {
            entry: None,
            stack: 640,
            priority: 0,
            ready: true,
        };
        tasks
    };
    const TIMER: bool = cfg!(feature = "bad-irq");
    const TABLE: &'static [Binding] = &[
        Binding(
            Service(16),
            1,
            WakeIn(
                if cfg!(feature = "bad-overlap") { 0 } else { 1 },
                if cfg!(feature = "bad-range") {
                    N + 1
                } else {
                    N
                },
            ),
        ),
        Binding::new(Service(17), All, Park),
        Binding::new(Service(18), All, Local),
        Binding::new(
            Service(19),
            Tasks(if cfg!(feature = "bad-list") {
                &[N - 1, N - 1]
            } else {
                &[N - 1]
            }),
            Local,
        ),
        Binding(Service(20), 1, Choose),
        if cfg!(feature = "bad-irq") {
            Binding(Tick, 255, Choose)
        } else {
            Binding::new(Service(21), All, Local)
        },
    ];
    fn init() -> (Policy, Hook) {
        (Policy, Hook)
    }
    fn start(io: &mut impl Input) -> ! {
        for _ in 0..2 {
            assert_eq!(io.invoke(16, N as u32), DENIED);
            for id in 1..N {
                assert_eq!(io.invoke(16, id as u32), 0);
            }
            assert_eq!(io.invoke(16, (N - 1) as u32), DENIED);
            assert_eq!(io.invoke(20, 0), 0);
            io.send(0xa5);
        }
        loop {
            core::hint::spin_loop()
        }
    }
}
impl Mapper<Context<B>> for Policy {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context<B>) -> usize {
        let id = c.caller();
        match r {
            Service(17) => {
                assert_eq!(c.argument(0), Some(id as u32));
                c.reply(id as u32);
            }
            Service(20) => {}
            Service(18 | 19) => {
                c.reply(id as u32);
                return id;
            }
            Service(21) => return N,
            _ => return id,
        }
        // Each worker reports once in descending order. Never select a dormant slot.
        let next = (1..N).rev().find(|&i| c.is_ready(i)).unwrap_or(0);
        assert_eq!(next, if id == 0 { N - 1 } else { id - 1 });
        next
    }
}
impl Injector<Policy, usize> for Hook {
    fn inject(&mut self, _: &mut Policy, _: usize, _: &mut usize) {}
}
