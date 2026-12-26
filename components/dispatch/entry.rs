#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(not(tt_open))]
compile_error!("use the startup linker");
use application::System as Selected;
use tt_dispatch::{Event, Input, Router, Services, System};
use tt_startup::Console;
type Program = Router<Selected, { tt_dispatch::bytes(COUNT) }, { Selected::TABLE.len() }>;
const TIMER: bool = Selected::TIMER;
const RX: bool = Selected::RX;
const COUNT: usize = tt_dispatch::count::<Selected>();
const CUSTOM: bool = !Selected::TASKS.is_empty();
const fn size(id: usize) -> usize {
    if CUSTOM {
        Selected::TASKS[id].stack
    } else {
        port::DEFAULT
    }
}
#[path = "../../assembly/port.rs"]
mod port;
#[cfg(target_arch = "arm")]
use port::{init, sibling};
impl Services for port::Device {
    fn invoke(&mut self, n: u8, v: u32) -> u32 {
        self.call(n, v)
    }
}
impl Input for port::Device {
    fn poll(&mut self) -> Option<Event> {
        Console::poll(self)
    }
    fn send(&mut self, v: u8) {
        Console::send(self, v)
    }
}
fn main_task(mut io: port::Device) -> ! {
    Selected::start(&mut io)
}
fn other_task(mut io: port::Device) -> ! {
    let entry = if CUSTOM {
        Selected::TASKS[port::current()].entry
    } else {
        Selected::WORKER
    };
    entry.unwrap()(&mut io)
}
