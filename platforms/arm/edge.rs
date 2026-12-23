#![no_std]
#![no_main]
#[allow(dead_code)]
mod board;
const ROLE: u8 = 0;
type State = board::edge::State;
fn init() -> (State, usize) {
    (
        State::default(),
        board::frame(board::bottom() + 1024, board::edge::run as usize),
    )
}
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
