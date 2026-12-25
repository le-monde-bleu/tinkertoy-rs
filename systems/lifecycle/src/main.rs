#![no_std]
#![no_main]
mod app;
#[cfg(feature = "alloc")]
#[path = "../../../platforms/shared/arena.rs"]
#[allow(dead_code)]
mod arena;
#[path = "../../common/assembly.rs"]
mod assembly;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;
#[cfg(target_arch = "arm")]
mod board;
#[cfg(target_arch = "arm")]
fn init() -> (app::State, usize) {
    board::stack_tops();
    app::State::new()
}
#[cfg(target_arch = "arm")]
fn sibling(_: &app::State, _: usize) -> usize {
    unreachable!()
}
