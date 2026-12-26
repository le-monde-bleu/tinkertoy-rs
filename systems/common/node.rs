//! The consumer supplies the policy and task count. No role registry.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[cfg(not(tt_open))]
compile_error!("use the startup linker");
#[allow(unused_imports)]
use tt_startup::{invoke, wait, write, Action, Context, Device, Policy, Trap, DEFAULT};
#[allow(dead_code)]
mod assembly;
#[allow(dead_code)]
fn idle() -> ! {
    loop {
        wait()
    }
}
include!(concat!(env!("CARGO_MANIFEST_DIR"), "/system.rs"));
tt_startup::install!(crate::Driver, crate::COUNT);
