//! The port releases the old frame borrow before requesting a sibling.
#[path = "../../common/job_arm.rs"]
mod board;
fn init() -> (board::State, usize) {
    board::start()
}
fn sibling(_: &board::State, _: usize) -> usize {
    unreachable!("no sibling in single-task Pipeline")
}
