//! A trusted binary target; the application is a separate safe crate.
#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(not(tt_open))]
compile_error!("use the startup linker");
#[cfg(target_arch = "arm")]
use port::{init, sibling};
#[path = "port.rs"]
mod port;

use application::System as Selected;
use tt_startup::System;
const TIMER: bool = Selected::TIMER;
const RX: bool = Selected::RX;
const COUNT: usize = if Selected::WORKER.is_some() { 2 } else { 1 };

const CUSTOM: bool = false;
const fn size(_: usize) -> usize {
    port::DEFAULT
}
use tinkertoy_rs::task::Request;
struct Program;
impl Program {
    fn boot() -> Self {
        Self
    }
    fn dispatch(&mut self, id: usize, request: Request, _: u32) -> (usize, u32) {
        if request == Request::Service(2) && COUNT == 2 {
            (id ^ 1, 0)
        } else {
            (id, u32::MAX)
        }
    }
}
fn main_task(io: port::Device) -> ! {
    Selected::start(io)
}
fn other_task(_: port::Device) -> ! {
    Selected::WORKER.unwrap()(port::pass)
}
