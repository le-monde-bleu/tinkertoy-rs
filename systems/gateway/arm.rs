#[allow(dead_code)]
#[path = "../common/arm/mod.rs"]
mod board;
type State = board::Gateway;
fn init() -> (State, usize) {
    let g = board::make_gateway();
    let sp = g.0.threads[1].stack.sp;
    (g, sp)
}
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
