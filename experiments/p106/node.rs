//! One machine worker. Two independent logical job records, no new stack.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg_attr(feature = "typed", path = "typed.rs")]
#[cfg_attr(not(feature = "typed"), path = "manual.rs")]
mod binding;
use binding::*;
use tt_composition::{
    dispatch::{dispatch_with, Routine},
    Client, Recipe,
};
use tt_modules::{scheduler::Multi, services::Request, task::*};
use tt_startup::{Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

#[derive(Clone, Copy)]
struct Admit {
    sensor: u8,
    level: u8,
    ticket: u16,
}
struct Cancel(u8);

impl Admit {
    fn pack(self) -> u32 {
        (self.sensor as u32) | (self.level as u32) << 8 | (self.ticket as u32) << 16
    }
    fn parse(v: u32) -> Option<Self> {
        let [sensor, level, a, b] = v.to_le_bytes();
        (sensor != 0).then_some(Self {
            sensor,
            level,
            ticket: u16::from_le_bytes([a, b]),
        })
    }
}

type Job = Task<Recyclable<()>, Props>;
struct Node {
    tasks: Controller<Job, 2>,
    run: Multi<2, 4, false>,
    released: u8,
}
fn build(id: usize, args: Admit) -> Result<Job, u8> {
    Ok(Task::new(
        Recyclable {
            slot: id,
            allocation: (),
        },
        Props {
            base: Packed::new(id, 0, State::Vacant).ok_or(0u8)?,
            extra: (args.sensor, args.ticket),
        },
        (),
    ))
}
impl Config<1> for Node {
    const TIMER: bool = false;
    const RX: bool = false;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Node {
    type State = Self;
    fn boot() -> Self {
        Self {
            tasks: Controller::default(),
            run: Multi::new(1),
            released: 0,
        }
    }
    fn main(mut io: Device) -> ! {
        assert!(io.call(32, 0) == u32::MAX);
        assert!(io.call(33, 256) == u32::MAX);
        assert!(io.call(34, 0) == u32::MAX);
        let mut port = Client::<Self, _, Routine<Self>>::new(|n, v| io.call(n, v));
        let first = Admit {
            sensor: 7,
            level: 1,
            ticket: 0x2134,
        };
        let second = Admit {
            sensor: 255,
            level: 3,
            ticket: 65535,
        };
        assert!(admit(&mut port, Admit { level: 4, ..first }).is_none());
        assert!(admit(&mut port, first) == Some(0));
        assert!(admit(&mut port, second) == Some(1));
        assert!(admit(&mut port, first).is_none());
        assert!(cancel(&mut port, Cancel(0)).is_none());
        assert!(cancel(&mut port, Cancel(1)) == Some(65535));
        assert!(cancel(&mut port, Cancel(1)).is_none());
        assert!(admit(&mut port, first) == Some(1));
        assert!(cancel(&mut port, Cancel(1)) == Some(0x2134));
        tt_startup::write(b"JOBS OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Node {
    fn handle(&mut self, ctx: Context, trap: Trap, value: u32) -> Action {
        let Trap::Service(id) = trap else {
            return Action::Run(ctx.current, u32::MAX);
        };
        let d = dispatch_with(
            &Self::TABLE,
            self,
            Request {
                caller: ctx.current,
                id,
                value,
            },
            &mut (),
        );
        Action::Run(d.next, d.result)
    }
}
tt_startup::install!(crate::Node);
