#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use irrigation_protocol::Gateway;
use tt_composition::{
    dispatch::{dispatch_with, Routine},
    Binding, Client, Recipe, Table,
};
use tt_irrigation::Readers;
use tt_modules::services::{Call, Decision, Request};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};
const START: u8 = 16;
const RECEIVE: u8 = 17;
const WORD: u8 = 18;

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
    tasks.block();
    r.resume(tasks.current(), 0)
}
fn word(tasks: &mut Readers, r: Request) -> Decision {
    r.resume(r.caller, tasks.word(r.caller, r.value).unwrap_or(u32::MAX))
}
impl Recipe<Routine<Readers>> for Driver {
    const TABLE: Table<Routine<Readers>> = Table::new(&[
        Binding::route(START, start),
        Binding::route(RECEIVE, block),
        Binding::route(WORD, word),
    ]);
}
fn receive(port: &mut (impl Call<RECEIVE> + Call<WORD>), input: &mut [u8; 32]) {
    assert_eq!(Call::<RECEIVE>::call(port, 0), 0);
    for (i, w) in input.chunks_exact_mut(4).enumerate() {
        // All 32-bit payloads are legal, including 0xffff_ffff.
        w.copy_from_slice(&Call::<WORD>::call(port, i as u32).to_le_bytes());
    }
}
const COUNT: usize = 4;
struct Driver {
    tasks: Readers,
}
impl Config<COUNT> for Driver {
    const STACKS: [usize; COUNT] = [DEFAULT; COUNT];
    const TIMER: bool = false;
    const RX: bool = true;
}
impl Startup<COUNT> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self {
            tasks: Readers::default(),
        }
    }
    fn main(_: Device) -> ! {
        let mut port = Client::<Self, _, Routine<Readers>>::new(invoke);
        assert_eq!(Call::<START>::call(&mut port, 0), 0);
        loop {
            tt_startup::wait()
        }
    }
    fn worker(_: Device) -> ! {
        let mut input = [0; 32];
        let mut output = [0; 64];
        let mut port = Client::<Self, _, Routine<Readers>>::new(invoke);
        loop {
            receive(&mut port, &mut input);
            if let Some(n) =
                demo_gateway::App::handle(&input, &mut output).filter(|n| *n <= output.len())
            {
                write(&output[..n])
            }
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        let id = c.current;
        assert_eq!(id, self.tasks.current());
        match t {
            Trap::Service(number) => {
                let d = dispatch_with(
                    &Self::TABLE,
                    &mut self.tasks,
                    Request {
                        caller: id,
                        id: number,
                        value: arg,
                    },
                    &mut (),
                );
                if d.result != 0 || number == WORD {
                    return Action::Run(d.next, d.result);
                }
            }
            Trap::Receive => {}
            _ => return Action::Run(id, u32::MAX),
        }
        self.tasks.drain(c.read);
        Action::Run(self.tasks.current(), 0)
    }
}
tt_startup::install!(crate::Driver, crate::COUNT);
