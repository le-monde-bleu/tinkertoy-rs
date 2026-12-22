#![no_std]
#![no_main]
#[allow(dead_code)]
mod board;
const ROLE: u8 = 0;
type Schedule = tinkertoy_rs::runtime::Sensor;
type State = board::Device;
fn init() -> (State, usize) {
    (
        board::make_device(),
        board::frame(board::bottom() + 1024, run as usize),
    )
}
fn sibling(state: &State, plan: usize) -> usize {
    state.start(tinkertoy_rs::runtime::Id((plan & 7) as u8), plan & !7)
}
include!(env!("ASSEMBLY"));
#[forbid(unsafe_code)]
extern "C" fn run() -> ! {
    assert!(board::emit(&[pipeline()]));
    board::idle()
}
