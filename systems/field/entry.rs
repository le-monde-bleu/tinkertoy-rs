#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
mod stage;
fn pipeline() -> u8 {
    match stage::run::<application::Buffer<usize>, application::Store>(application::acquire()) {
        Ok(values) => application::evaluate(values),
        #[cfg(target_arch = "x86")]
        Err(_) => machine::fatal(),
        #[cfg(target_arch = "arm")]
        Err(_) => panic!("meter contract"),
    }
}
#[cfg(target_arch = "x86")]
#[path = "../../platforms/ia32/app_pipeline.rs"]
mod app;
#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;
