//! LM3S811 startup bindings. Keep the device's sensor scheduler separate
//! from the policy used by the application inside system::pipeline.
#[path = "../../../platforms/arm/board/mod.rs"]
#[allow(dead_code)]
mod board;
use super::pipeline;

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

#[forbid(unsafe_code)]
extern "C" fn run() -> ! {
    assert!(board::emit(&[pipeline()]));
    board::idle()
}
