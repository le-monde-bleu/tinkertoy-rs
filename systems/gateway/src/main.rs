#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;

#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/app_gateway.rs"]
mod app;
#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "arm")]
use arm::{init, sibling};
