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
use tinkertoy_rs::wire::*;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/app_events.rs"]
mod app;
#[allow(dead_code)]
#[cfg(target_arch = "arm")]
#[path = "../../../platforms/arm/board/mod.rs"]
mod board;
#[cfg(target_os = "none")]
const ROLE: u8 = 15;
#[cfg(target_os = "none")]
type Schedule = urgent::Urgent;
#[cfg(target_os = "none")]
type State = board::Device;
#[cfg(target_os = "none")]
fn init() -> (State, usize) {
    (
        board::make_device(),
        board::frame(board::bottom() + 1024, board::idle as usize),
    )
}
#[cfg(target_os = "none")]
fn sibling(state: &State, plan: usize) -> usize {
    state.start(tinkertoy_rs::runtime::Id((plan & 7) as u8), plan & !7)
}
