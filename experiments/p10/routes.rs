#![no_std]
#![no_main]
#![forbid(unsafe_code)]

#[allow(dead_code)]
mod app;
use tt_composition::dispatch::{dispatch_with, Routine};
use tt_modules::{
    services::{Decision, Request},
    task::*,
};
use tt_startup::{Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

#[cfg(feature = "compact")]
type Record = Packed;
#[cfg(not(feature = "compact"))]
type Record = Attributes;
#[cfg(feature = "hooks")]
#[derive(Default)]
struct Hooks(u32);
#[cfg(feature = "hooks")]
impl tt_composition::dispatch::Injector for Hooks {
    fn before(&mut self, _: Request) {
        self.0 += 1
    }
    fn after(&mut self, r: Request, d: Decision) {
        if r.id == 32 {
            assert!(d.result + 2 == self.0)
        }
    }
}
#[cfg(not(feature = "hooks"))]
type Hooks = ();

#[derive(Default)]
struct Driver(Controller<Record, 2>, Hooks);
impl Config<1> for Driver {
    const TIMER: bool = false;
    const RX: bool = false;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self::default()
    }
    fn main(mut io: Device) -> ! {
        assert_eq!(io.call(33, 0), u32::MAX);
        app::sample(|v| io.call(32, v));
        tt_startup::write(b"AIR OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
fn submit(c: &mut Controller<Record, 2>, r: Request) -> Decision {
    let priority = u8::from(r.value >= 80) * 3;
    let index = c
        .create(
            |id| {
                #[cfg(feature = "compact")]
                let row = Packed::new(id, priority, State::Ready).unwrap();
                #[cfg(not(feature = "compact"))]
                let row = Attributes {
                    id,
                    priority,
                    state: State::Ready,
                    quantum: (),
                };
                Ok::<_, ()>(row)
            },
            |id, t| t.id() == id && t.priority() == priority,
        )
        .unwrap();
    r.resume(r.caller, u32::from(c.get(index).unwrap().priority() > 0))
}
impl Policy for Driver {
    fn handle(&mut self, ctx: Context, trap: Trap, value: u32) -> Action {
        let Trap::Service(id) = trap else {
            return Action::Run(ctx.current, u32::MAX);
        };
        #[cfg(feature = "table")]
        const MAP: tt_composition::Table<Routine<Controller<Record, 2>>> =
            tt_composition::Table::new(&[tt_composition::Binding::route(32, submit)]);
        #[cfg(feature = "table")]
        let map = MAP;
        #[cfg(not(feature = "table"))]
        let map = |n: u8| -> Option<Routine<Controller<Record, 2>>> {
            if n == 32 {
                Some(submit)
            } else {
                None
            }
        };
        let d = dispatch_with(
            &map,
            &mut self.0,
            Request {
                caller: ctx.current,
                id,
                value,
            },
            &mut self.1,
        );
        Action::Run(d.next, d.result)
    }
}
tt_startup::install!(crate::Driver);
