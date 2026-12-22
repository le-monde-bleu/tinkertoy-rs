#[allow(dead_code)]
#[path = "../common/arm/mod.rs"]
mod board;
type State = board::Device;
fn init() -> (State, usize) {
    let mut state = board::make_device();
    let idle = board::frame(board::bottom() + 1024, board::idle as usize);
    // The original starts with a reader already scheduled over idle.
    let sp = state.post(tt_execution::runtime::Id(1), idle);
    (state, sp)
}
fn sibling(state: &State, plan: usize) -> usize {
    state.start(tt_execution::runtime::Id((plan & 7) as u8), plan & !7)
}
