#![no_std]
#![no_main]
#[allow(dead_code)]
#[path = "../../../examples/board/mod.rs"]
mod board;
const ROLE: u8 = 0;
type Schedule = tinkertoy_rs::runtime::Sensor;
type State = board::interaction::State;
include!(env!("ASSEMBLY"));
fn init() -> (State, usize) {
    (
        State::default(),
        board::frame(
            board::bottom() + 1024,
            board::interaction::consumer as usize,
        ),
    )
}
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
