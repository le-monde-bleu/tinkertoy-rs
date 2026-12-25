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
