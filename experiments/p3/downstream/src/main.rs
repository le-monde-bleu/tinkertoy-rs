#![no_std]
#![no_main]
#![forbid(unsafe_code)]

use field_node::Field;
use tt_composition::Recipe;
use tt_startup::{Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

struct Driver;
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
        let result = field_node::read(|id, value| io.call(id, value));
        assert_eq!(result, field_node::local());
        tt_startup::write(b"FIELD OK\n");
        loop {
            tt_startup::wait()
        }
    }
}

impl Policy for Driver {
    fn handle(&mut self, ctx: Context, trap: Trap, value: u32) -> Action {
        let result = match trap {
            Trap::Service(id) => Field::TABLE.dispatch(id, value),
            _ => None,
        };
        Action::Run(ctx.current, result.unwrap_or(u32::MAX))
    }
}

tt_startup::install!(crate::Driver);
