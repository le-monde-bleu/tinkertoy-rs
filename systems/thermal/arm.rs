#[allow(dead_code)]
#[path = "../common/arm/mod.rs"]
mod board;
type State = board::Device;
fn init() -> (State, usize) {
    (
        board::make_device(),
        board::frame(board::bottom() + 1024, board::idle as usize),
    )
}
fn sibling(state: &State, plan: usize) -> usize {
    state.start(tt_execution::runtime::Id((plan & 7) as u8), plan & !7)
}
