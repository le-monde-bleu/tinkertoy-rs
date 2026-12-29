#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_composition::{
    dispatch::{dispatch_with, Routine},
    Binding, Client, Recipe, Table,
};
use tt_modules::{
    scheduler::{
        assembly::{Create, Handle},
        Multi,
    },
    services::{notification::*, Request},
};
use tt_startup::{write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

// Pair requires Schedule<2, 1, true>. Use the same slot count for the machine.
const SLOTS: usize = 2;
type Scheduler = Multi<SLOTS, 1, true>;
type State = Pair<Scheduler>;
struct Driver(State);
impl Recipe<Routine<State>> for Driver {
    const TABLE: Table<Routine<State>> = Table::new(&[
        Binding::route(WAIT, State::receive),
        Binding::route(NOTIFY, State::wake),
    ]);
}
impl Config<SLOTS> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const STACKS: [usize; SLOTS] = [DEFAULT; SLOTS];
}
impl Startup<SLOTS> for Driver {
    type State = Self;
    fn boot() -> Self {
        let mut s = Scheduler::new(1);
        for id in 0..SLOTS {
            assert_eq!(s.send(Create(id, 0)), Ok(Some(0)));
        }
        Self(Pair::new(s))
    }
    fn main(mut io: Device) -> ! {
        write(b"P7 MAIN\n");
        assert_eq!(io.call(15, 0), u32::MAX);
        assert_eq!(io.call(NOTIFY, 3), u32::MAX);
        assert_eq!(io.call(WAIT, 256), u32::MAX);
        let mut p = Client::<Self, _, Routine<State>>::new(|n, v| io.call(n, v));
        wait(&mut p, 3).unwrap();
        write(b"P7 MAIN ACK3\n");
        wait(&mut p, 9).unwrap();
        write(b"P7 MAIN ACK9\n");
        loop {
            tt_startup::wait()
        }
    }
    const WORKER: Option<tt_startup::Handler> = Some(worker);
}
extern "C" fn worker() -> ! {
    write(b"P7 WORKER\n");
    assert_eq!(tt_startup::invoke(255, 0), u32::MAX);
    assert_eq!(tt_startup::invoke(NOTIFY, 9), u32::MAX);
    write(b"P7 REJECT OK\n");
    let mut p = Client::<Driver, _, Routine<State>>::new(tt_startup::invoke);
    notify(&mut p, 3).unwrap();
    write(b"P7 WORKER ACK3\n");
    notify(&mut p, 9).unwrap();
    unreachable!()
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, value: u32) -> Action {
        let Trap::Service(id) = t else { unreachable!() };
        assert_eq!(self.0.scheduler().current(), Some(c.current));
        let d = dispatch_with(
            &Self::TABLE,
            &mut self.0,
            Request {
                caller: c.current,
                id,
                value,
            },
            &mut (),
        );
        assert_eq!(self.0.scheduler().current(), Some(d.next));
        Action::Run(d.next, d.result)
    }
}
tt_startup::install!(crate::Driver);
