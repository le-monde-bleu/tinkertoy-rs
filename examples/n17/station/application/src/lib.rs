//! A coordinator and independent permanent channels. Each round wakes all
//! channels, dispatches by priority and checks their replies in execution order.
#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Request::*, *};

const N: usize = if cfg!(feature = "single") {
    1
} else if cfg!(feature = "pair") {
    2
} else if cfg!(feature = "triple") {
    3
} else if cfg!(feature = "four") {
    4
} else if cfg!(feature = "eight") {
    8
} else if cfg!(feature = "bad-count") {
    9
} else {
    6
};
const ALL: u8 = if N >= 8 { 255 } else { ((1u16 << N) - 1) as u8 };

fn channel<const ID: u8>(io: &mut dyn Services) -> ! {
    let mut epoch = 0u8;
    loop {
        epoch = epoch.wrapping_add(1);
        let tag = u32::from_be_bytes([ID, epoch, 0x3a, 0x7c]);
        let saved = core::hint::black_box([tag; 4]);
        assert_eq!(io.invoke(17, tag), tag);
        assert_eq!(core::hint::black_box(saved), [tag; 4]);
    }
}

const TASKS: [Task; N] = {
    let entries: [fn(&mut dyn Services) -> !; 8] = [
        channel::<1>,
        channel::<2>,
        channel::<3>,
        channel::<4>,
        channel::<5>,
        channel::<6>,
        channel::<7>,
        channel::<8>,
    ];
    let mut t = [Task {
        entry: None,
        stack: 1024,
        priority: 0,
        ready: !cfg!(feature = "bad-main"),
    }; N];
    let mut i = 1;
    while i < N {
        t[i] = Task {
            entry: if cfg!(feature = "bad-entry") {
                None
            } else {
                Some(entries[i - 1])
            },
            stack: if cfg!(feature = "uniform") {
                768
            } else {
                512 + 64 * (i % 3)
            },
            priority: if cfg!(feature = "reverse") {
                (N - i) as u8
            } else {
                i as u8
            },
            ready: false,
        };
        i += 1;
    }
    if cfg!(feature = "uniform") {
        t[0].stack = 768;
    }
    if cfg!(feature = "bad-stack") {
        t[0].stack = 513;
    }
    if cfg!(feature = "too-large") {
        t[0].stack = 8192;
    }
    t
};
const ROUTES: [Binding; N + 2] = {
    let mut table = [const { Binding(Service(16), 1, Choose) }; N + 2];
    table[1] = Binding(
        Service(17),
        if N == 1 { 1 } else { ALL ^ 1 },
        if N == 1 { Local } else { Park },
    );
    table[2] = Binding(
        Service(18),
        if cfg!(feature = "bad-mask") { 0 } else { 1 },
        Local,
    );
    let mut i = 1;
    while i < N {
        table[i + 2] = Binding(
            Service(32 + i as u8),
            1,
            Wake(if cfg!(feature = "bad-target") {
                N as u8
            } else {
                i as u8
            }),
        );
        i += 1;
    }
    table
};

pub struct System;
pub struct Schedule {
    order: [u8; 8],
    seen: usize,
    epoch: u8,
}
pub struct Audit;
impl Injector<Schedule, usize> for Audit {
    fn inject(&mut self, _: &mut Schedule, _: usize, _: &mut usize) {}
}
impl Mapper<Context> for Schedule {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context) -> usize {
        match r {
            Service(16) => {
                self.epoch = self.epoch.wrapping_add(1);
                self.seen = 0;
            }
            Service(17) => {
                let word = c.argument(0).unwrap();
                assert_eq!(
                    word.to_be_bytes(),
                    [c.caller() as u8, self.epoch, 0x3a, 0x7c]
                );
                self.order[self.seen] = c.caller() as u8;
                self.seen += 1;
                c.reply(word);
            }
            Service(18) => {
                assert_eq!(self.seen, N - 1);
                c.reply(self.order[c.argument(0).unwrap() as usize] as u32);
                return 0;
            }
            _ => return 0,
        }
        (0..N)
            .filter(|&id| c.is_ready(id))
            .max_by_key(|&id| TASKS[id].priority)
            .unwrap()
    }
}
impl tt_dispatch::System for System {
    type Map = Schedule;
    type Hook = Audit;
    const TASKS: &'static [Task] = &TASKS;
    const TABLE: &'static [Binding] = &ROUTES;
    fn init() -> (Schedule, Audit) {
        (
            Schedule {
                order: [0; 8],
                seen: 0,
                epoch: 0,
            },
            Audit,
        )
    }
    fn start(io: &mut impl Input) -> ! {
        io.send(0x70 + N as u8);
        let mut epoch = 0u8;
        loop {
            epoch = epoch.wrapping_add(1);
            for i in 1..N {
                assert_eq!(io.invoke(32 + i as u8, 0), 0);
            }
            assert_eq!(io.invoke(16, 0), 0);
            for i in 0..N - 1 {
                let id = io.invoke(18, i as u32);
                io.send(id as u8);
            }
            io.send(epoch);
            if epoch == 32 {
                loop {
                    core::hint::spin_loop()
                }
            }
        }
    }
}
