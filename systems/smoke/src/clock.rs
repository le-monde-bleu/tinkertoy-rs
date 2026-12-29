//! Timer-only control. Keep the UART for test output, without an RX service.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_composition::{
    dispatch::{dispatch_with, Mapper, Routine},
    Binding, Client, Recipe, Table,
};
use tt_modules::services::{Call, Decision, Request};
use tt_startup::{write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

const TIME: u8 = 18;
struct Clock;
struct Counter(u32);
struct ReadTime;
impl TryFrom<u8> for ReadTime {
    type Error = ();
    fn try_from(id: u8) -> Result<Self, ()> {
        (id == TIME).then_some(Self).ok_or(())
    }
}
fn read(clock: &mut Counter, r: Request) -> Decision {
    if r.value != 0 {
        return r.deny();
    }
    r.resume(r.caller, clock.0)
}
impl Recipe<Routine<Counter>> for Clock {
    const TABLE: Table<Routine<Counter>> = Table::new(&[Binding::route(TIME, read)]);
}
impl Config<1> for Clock {
    const RX: bool = false;
    const TIMER: bool = true;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Clock {
    type State = Counter;
    fn boot() -> Counter {
        Counter(0)
    }
    fn main(mut io: Device) -> ! {
        for id in [16, 17] {
            assert_eq!(io.call(id, 0), u32::MAX);
        }
        let mut p = Client::<Self, _, Routine<Counter>>::new(|n, v| io.call(n, v));
        let start = Call::<TIME>::call(&mut p, 0);
        while Call::<TIME>::call(&mut p, 0) == start {
            tt_startup::wait()
        }
        write(b"P7 CLOCK OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Counter {
    fn handle(&mut self, c: Context, t: Trap, value: u32) -> Action {
        match t {
            Trap::Tick => {
                self.0 = self.0.wrapping_add(1);
                Action::Run(c.current, 0)
            }
            Trap::Service(id) => {
                let d = dispatch_with(
                    &|_: ReadTime| Clock::TABLE.route(TIME),
                    self,
                    Request {
                        caller: c.current,
                        id,
                        value,
                    },
                    &mut (),
                );
                Action::Run(d.next, d.result)
            }
            _ => unreachable!(),
        }
    }
}
tt_startup::install!(crate::Clock, 1);
