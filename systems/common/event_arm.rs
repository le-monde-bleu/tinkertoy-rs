use crate::events::State;
use tinkertoy_rs::runtime::Id;
#[path = "event_board.rs"]
pub(crate) mod board;
#[inline(always)]
fn init() -> (State, usize) {
    let sp = board::initial();
    let mut state = State::create();
    let sp = if cfg!(monitor) {
        state.post(Id(1), sp)
    } else {
        sp
    };
    (state, sp)
}
fn sibling(state: &State, plan: usize) -> usize {
    board::frame(
        plan & !7,
        state.domain.lookup(Id((plan & 7) as u8)).unwrap(),
    )
}
