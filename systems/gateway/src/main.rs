//! Gateway composition root. The queue and scheduler bindings live in lib.rs.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(feature = "batch"))]
use tt_gateway::Readers;
use tt_gateway::SLOTS;
#[cfg(feature = "batch")]
use tt_modules::services::pool::{Pool, Writer};
#[cfg(feature = "batch")]
type Readers = tt_gateway::ReaderSet<Option<Writer<'static, Driver, 32>>>;
#[cfg(feature = "batch")]
static POOL: Pool<Driver, { SLOTS - 1 }, 32> = Pool::new();
#[cfg(any(not(feature = "batch"), feature = "batch-copy"))]
use tt_modules::services::invoke as process;
use tt_modules::{
    dispatcher::{Binding, Recipe, Routine, Table},
    syscall::{Call, Client},
};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};
const START: u8 = 16;
const RECEIVE: u8 = 17;
#[cfg(feature = "batch")]
const BIND: u8 = 19;
#[cfg(not(feature = "batch"))]
const WORD: u8 = 18;

impl Recipe<Routine<Readers>> for Driver {
    const TABLE: Table<Routine<Readers>> = Table::new(&[
        Binding::route(START, Readers::start_service),
        #[cfg(feature = "batch")]
        Binding::route(RECEIVE, |tasks, r| tasks.grant_service(r, &POOL)),
        #[cfg(not(feature = "batch"))]
        Binding::route(RECEIVE, Readers::block_service),
        #[cfg(not(feature = "batch"))]
        Binding::route(WORD, Readers::word_service),
        #[cfg(feature = "batch")]
        Binding::route(BIND, Readers::slot_service),
    ]);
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
            tasks: tt_gateway::readers(),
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
#[cfg(not(feature = "batch"))]
fn receive(port: &mut (impl Call<RECEIVE> + Call<WORD>), input: &mut [u8; 32]) {
    assert!(Call::<RECEIVE>::call(port, 0) == 0);
    for (i, w) in input.chunks_exact_mut(4).enumerate() {
        // All 32-bit payloads are legal, including 0xffff_ffff.
        w.copy_from_slice(&Call::<WORD>::call(port, i as u32).to_le_bytes());
    }
}
extern "C" fn worker() -> ! {
    #[cfg(not(feature = "batch"))]
    let mut input = [0; 32];
    let mut output = [0; 64];
    let mut port = Client::<Driver, _, Routine<Readers>>::new(invoke);
    #[cfg(feature = "batch")]
    let mut rx = POOL
        .attach(Call::<BIND>::call(&mut port, 0) as usize)
        .unwrap();
    loop {
        #[cfg(feature = "batch")]
        let ticket = {
            let t = rx.request().unwrap();
            assert_eq!(Call::<RECEIVE>::call(&mut port, t.sequence()), 0);
            t
        };
        #[cfg(all(feature = "batch", not(feature = "batch-copy")))]
        let reply = rx
            .with_frame(ticket, |frame| {
                demo_gateway::handle_from(|i| frame.get(i), &mut output)
            })
            .unwrap()
            .and_then(|len| output.get(..len));
        #[cfg(any(not(feature = "batch"), feature = "batch-copy"))]
        let reply = {
            #[cfg(feature = "batch")]
            let input = rx.take(ticket).unwrap();
            #[cfg(not(feature = "batch"))]
            receive(&mut port, &mut input);
            process(&input, &mut output, demo_gateway::handle)
        };
        if let Some(reply) = reply {
            write(reply)
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        assert!(c.current == self.tasks.current());
        tt_composition::machine::dispatch_rx(
            &mut self.tasks,
            &Self::TABLE,
            c,
            t,
            arg,
            |id| matches!(id, START | RECEIVE),
            Readers::pump,
        )
    }
}
tt_startup::install!(crate::Driver);
