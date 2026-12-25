#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]

mod system;
use system::pipeline;

#[cfg(target_arch = "arm")]
mod arm;

#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/app_pipeline.rs"]
mod app;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;
