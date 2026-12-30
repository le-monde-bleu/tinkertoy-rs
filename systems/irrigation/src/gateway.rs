#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[path = "gateway/pool.rs"]
mod pool;
use tt_irrigation::SLOTS;
type Readers = tt_irrigation::Readers<pool::Writer>;
use tt_modules::services::invoke as process;
use tt_modules::{
    dispatcher::{Binding, Decision, Recipe, Request, Routine, Table},
    syscall::{Call, Client},
};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};
const START: u8 = 16;
const RECEIVE: u8 = 17;

fn start(tasks: &mut Readers, r: Request) -> Decision {
    if r.caller != 0 || r.value != 0 {
        return r.deny();
    }
    tasks.start();
    r.resume(tasks.current(), 0)
}
fn block(tasks: &mut Readers, r: Request) -> Decision {
    if r.caller == 0 || r.value != 0 {
        return r.deny();
    }
    let Some(writer) = pool::reserve(r.caller) else {
        return r.deny();
    };
    tasks.block(writer);
    r.resume(tasks.current(), 0)
}
impl Recipe<Routine<Readers>> for Driver {
    const TABLE: Table<Routine<Readers>> =
        Table::new(&[Binding::route(START, start), Binding::route(RECEIVE, block)]);
}
struct Driver {
    tasks: Readers,
}
impl Config<SLOTS> for Driver {
    const STACKS: [usize; SLOTS] = [DEFAULT; SLOTS];
    const TIMER: bool = false;
    const RX: bool = true;
}
impl Startup<SLOTS> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self {
            tasks: Readers::default(),
        }
    }
    fn main(_: Device) -> ! {
        let mut port = Client::<Self, _, Routine<Readers>>::new(invoke);
        assert!(Call::<START>::call(&mut port, 0) == 0);
        loop {
            tt_startup::wait()
        }
    }
    const WORKER: Option<tt_startup::Handler> = Some(worker);
}
extern "C" fn worker() -> ! {
    let mut output = [0; 64];
    let mut port = Client::<Driver, _, Routine<Readers>>::new(invoke);
    loop {
        let id = Call::<RECEIVE>::call(&mut port, 0);
        let input = pool::take(id).expect("unpublished frame");
        if let Some(reply) = process(&input.0, &mut output, demo_gateway::handle) {
            write(reply)
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        let id = c.current;
        assert!(id == self.tasks.current());
        match t {
            Trap::Service(number) => {
                let d = Self::TABLE.dispatch_to(&mut self.tasks, id, number, arg);
                if d.result != 0 {
                    return Action::Run(d.next, d.result);
                }
            }
            Trap::Receive => {}
            _ => return Action::Run(id, u32::MAX),
        }
        self.tasks.drain(c.read);
        // The port writes the reply into the *caller's* saved frame.
        // Dispatch can resume a different worker. Only RECEIVE returns a slot.
        let reply = if matches!(t, Trap::Service(RECEIVE)) {
            id as u32
        } else {
            0
        };
        Action::Run(self.tasks.current(), reply)
    }
}
tt_startup::install!(crate::Driver);
