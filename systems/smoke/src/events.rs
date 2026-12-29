#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_modules::execution::{Events, Registry};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap};
const POST: u8 = 16;
const DONE: u8 = 17;
const REPLACE: u8 = 18;
const D: usize = 2;
fn finish() -> ! {
    invoke(DONE, 0);
    unreachable!()
}
extern "C" fn first() -> ! {
    let mut guard = [0x3cu8; 48];
    core::hint::black_box(&mut guard);
    assert_eq!(tt_smoke::sample(core::hint::black_box(4095)), 3300);
    write(b"P8 EVENT 3300\n");
    assert_eq!(invoke(POST, 2), 0);
    assert_eq!(core::hint::black_box(&guard), &[0x3c; 48]);
    write(b"P8 PARENT OK\n");
    finish()
}
extern "C" fn nested() -> ! {
    write(b"P8 NESTED\n");
    // A queued activation resolves its binding only when it starts.
    assert_eq!(invoke(POST, 1), 0);
    assert_eq!(invoke(REPLACE, 1), 0);
    assert_eq!(invoke(22, 0), u32::MAX);
    finish()
}
extern "C" fn replacement() -> ! {
    write(b"P8 REPLACED\n");
    finish()
}
struct Driver(Events<Registry<3>, D, 1, true>);
impl Config<1> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const DEPTH: usize = D;
    const STACKS: [usize; 1] = [2048];
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self(Events::new(Registry([None, Some(first), Some(nested)])))
    }
    fn main(mut io: Device) -> ! {
        assert_eq!(io.call(DONE, 0), u32::MAX);
        assert_eq!(io.call(POST, 1), 0);
        write(b"P8 EVENTS OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, _: Context, t: Trap, v: u32) -> Action {
        match t {
            Trap::Service(POST) => match self.0.post(v as usize) {
                Ok(Some(h)) => Action::Enter(h),
                Ok(None) => Action::Run(0, 0),
                Err(_) => Action::Run(0, u32::MAX),
            },
            Trap::Service(REPLACE) if self.0.current() == 2 && v == 1 => {
                self.0.bind(1, Some(replacement)).unwrap();
                Action::Run(0, 0)
            }
            Trap::Service(DONE) if self.0.current() != 0 => {
                Action::Return(self.0.complete().unwrap())
            }
            _ => Action::Run(0, u32::MAX),
        }
    }
}
tt_startup::install!(crate::Driver, 1);
