//! Static policy adapter. Machine code and storage come from tt-startup.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(tt_open))]
compile_error!("use the startup linker");
use application::System as Selected;
use tt_dispatch::{Event, Input, Request, Router, Services, System};
use tt_startup::{Console, Device, Policy, Trap};

const COUNT: usize = tt_dispatch::count::<Selected>();
type Program = Router<Selected, { tt_dispatch::bytes(COUNT) }, { Selected::TABLE.len() }>;
struct Adapter(Program);
struct Io(Device);
impl Services for Io {
    fn invoke(&mut self, n: u8, v: u32) -> u32 {
        self.0.call(n, v)
    }
}
impl Input for Io {
    fn poll(&mut self) -> Option<Event> {
        self.0.poll()
    }
    fn send(&mut self, v: u8) {
        self.0.send(v)
    }
}
impl Policy<COUNT> for Adapter {
    const TIMER: bool = Selected::TIMER;
    const RX: bool = Selected::RX;
    const CUSTOM: bool = !Selected::TASKS.is_empty();
    const STACKS: [usize; COUNT] = {
        let mut sizes = [tt_startup::DEFAULT; COUNT];
        let mut i = 0;
        while Self::CUSTOM && i < COUNT {
            sizes[i] = Selected::TASKS[i].stack;
            i += 1;
        }
        sizes
    };
    fn boot() -> Self {
        Self(Program::boot())
    }
    fn dispatch(&mut self, current: usize, trap: Trap, arg: u32) -> (usize, u32) {
        let r = match trap {
            Trap::Tick => Request::Tick,
            Trap::Receive => Request::Receive,
            Trap::Service(id) => Request::Service(id),
        };
        self.0.dispatch(current, r, arg)
    }
    fn main(io: Device) -> ! {
        Selected::start(&mut Io(io))
    }
    fn worker(io: Device) -> ! {
        let entry = if Self::CUSTOM {
            Selected::TASKS[io.current()].entry
        } else {
            Selected::WORKER
        };
        entry.unwrap()(&mut Io(io))
    }
}
tt_startup::install!(crate::Adapter, crate::COUNT);
