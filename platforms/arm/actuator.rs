#![cfg_attr(target_os = "none", no_std, no_main)]
#[cfg(not(target_os = "none"))]
fn main() {
    println!("Use tools/build.py for the LM3S811EVB target")
}
#[cfg(target_os = "none")]
#[allow(dead_code)]
mod board;
#[cfg(target_os = "none")]
const ROLE: u8 = 1;
#[cfg(target_os = "none")]
type Schedule = tinkertoy_rs::runtime::Valve;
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
