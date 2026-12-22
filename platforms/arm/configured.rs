#![no_std]
#![no_main]
#[path = "../shared/lifecycle.rs"]
mod app;
#[allow(dead_code)]
mod board;
use app::State;
const ROLE: u8 = 3;
type Schedule = tinkertoy_rs::runtime::Sensor;
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
fn init() -> (State, usize) {
    board::stack_tops();
    State::new()
}
