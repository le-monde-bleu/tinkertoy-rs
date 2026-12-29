//! One permanent task. No timer, RX, heap, worker, or external service table.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(tt_open))]
compile_error!("missing boot configuration");

use tt_modules::{
    dispatcher::{Binding, Recipe, Service, Table},
    syscall::Client,
};
use tt_startup::{write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

struct Rotate;
impl Service for Rotate {
    fn handle(value: u32) -> u32 {
        value.rotate_left(8)
    }
}

struct Driver;
impl Recipe for Driver {
    const TABLE: Table = Table::new(&[Binding::new::<Rotate>(16)]);
}

impl Config<1> for Driver {
    const TIMER: bool = false;
    const RX: bool = false;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self
    }

    fn main(mut io: Device) -> ! {
        write(b"P2 BOOT\n");
        let input = tt_smoke::run(0x42).unwrap() as u32;
        let mut port = Client::<Self, _>::new(|id, arg| io.call(id, arg));
        assert_eq!(tt_smoke::check(&mut port, 0x1324_5600 | input), 0x2456_4213);
        // Deliberately exercise an unbound number outside the typed application.
        assert_eq!(io.call(17, 0), u32::MAX);
        let mut port = Client::<Self, _>::new(|id, arg| io.call(id, arg));
        assert_eq!(tt_smoke::check(&mut port, 0xdead_beef), 0xadbe_efde);
        write(b"P2 RETURN OK\n");
        #[cfg(feature = "probe")]
        write(b"P2 REG OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, trap: Trap, value: u32) -> Action {
        assert_eq!(c.current, 0);
        assert!(c.offset < DEFAULT);
        let result = match trap {
            Trap::Service(id) => Self::TABLE.dispatch(id, value).unwrap_or(u32::MAX),
            _ => u32::MAX,
        };
        Action::Run(c.current, result)
    }
}

tt_startup::install!(crate::Driver);
