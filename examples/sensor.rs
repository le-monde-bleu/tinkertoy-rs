#![cfg_attr(target_os = "none", no_std, no_main)]
#[cfg(not(target_os = "none"))]
fn main() {
    println!("Use tools/build.py for the LM3S811EVB target")
}
#[cfg(target_os = "none")]
#[allow(dead_code)]
mod board;
#[cfg(target_os = "none")]
const ROLE: u8 = 0;
#[cfg(target_os = "none")]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(target_os = "none")]
type State = board::Device;
#[cfg(target_os = "none")]
fn init() -> (State, usize) {
    let mut state = board::make_device();
    let idle = board::frame(board::bottom() + 1024, board::idle as usize);
    // The original starts with a reader already scheduled over idle.
    let sp = state.post(tinkertoy_rs::runtime::Id(1), idle);
    (state, sp)
}
#[cfg(target_os = "none")]
fn sibling(state: &State, plan: usize) -> usize {
    state.start(tinkertoy_rs::runtime::Id((plan & 7) as u8), plan & !7)
}
