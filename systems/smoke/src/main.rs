//! One permanent task. No timer, RX, heap, worker, or external service table.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(tt_open))]
compile_error!("missing boot configuration");

use tt_startup::{write, Action, Context, Device, Policy, Trap, DEFAULT};

struct Driver;

impl Policy<1> for Driver {
    const DIRECT: bool = true;
    const TIMER: bool = false;
    const RX: bool = false;
    const STACKS: [usize; 1] = [DEFAULT];

    fn boot() -> Self {
        Self
    }

    fn handle(&mut self, c: Context, trap: Trap, value: u32) -> Action {
        assert_eq!(c.current, 0);
        assert!(c.offset < DEFAULT);
        let result = match trap {
            Trap::Service(16) => value.rotate_left(8),
            _ => u32::MAX,
        };
        Action::Run(c.current, result)
    }

    fn main(mut io: Device) -> ! {
        write(b"P2 BOOT\n");
        let input = tt_smoke::run(0x42).unwrap() as u32;
        assert_eq!(io.call(16, 0x1324_5600 | input), 0x2456_4213);
        assert_eq!(io.call(17, 0), u32::MAX);
        assert_eq!(io.call(16, 0xdead_beef), 0xadbe_efde);
        write(b"P2 RETURN OK\n");
        #[cfg(feature = "probe")]
        write(b"P2 REG OK\n");
        loop {
            tt_startup::wait()
        }
    }
}

tt_startup::install!(crate::Driver, 1);
