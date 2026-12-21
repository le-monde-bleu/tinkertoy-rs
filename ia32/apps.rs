//! Independent multiboot images. Only one role is linked into each ELF.
#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
#![no_main]
#[cfg(lifecycle)]
#[path = "app_lifecycle.rs"]
mod app;
#[cfg(gateway)]
#[path = "app_gateway.rs"]
mod app;
#[cfg(any(monitor, actuator))]
#[path = "app_events.rs"]
mod app;
#[cfg(dynamic)]
#[path = "../examples/board/arena.rs"]
mod arena;
mod machine;
#[cfg(dynamic)]
mod policies;

// Expose operations, never the raw port selector or IDT setup.
use machine::*;
#[cfg(lifecycle)]
use tinkertoy_rs::task::X86Frame;
#[cfg(not(lifecycle))]
use tinkertoy_rs::wire::*;
