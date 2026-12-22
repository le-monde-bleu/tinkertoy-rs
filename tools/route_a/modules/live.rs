#![no_std]
#![no_main]
#[allow(dead_code)]
#[path = "../../../platforms/arm/board/mod.rs"]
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
use tinkertoy_rs::{
    events::RegisterError,
    modules::*,
    request::Ring,
    runtime::Id,
    transfer::{Notice, OneShot, Phase},
};
include!(env!("ASSEMBLY"));
#[forbid(unsafe_code)]
extern "C" fn run() -> ! {
    let mut data = [0];
    let mut a = Sampler::<OneShot, Ring<()>, { u32::MAX }, Control>::new(&mut data);
    let mut input = Input::default();
    core::hint::black_box((&mut input, &mut a));
    for n in 0..8 {
        input.bind(Id(1), 1).unwrap();
        input.post(Id(1), core::hint::black_box(n)).unwrap();
        input.post(Id(1), n + 1).unwrap();
        assert!(input.post(Id(1), 9) == Err(Rejected::Storage));
        assert!(input.remove(Id(1)) == Err(RegisterError::Busy));
        input.bind(Id(1), 2).unwrap();
        for round in 0..2 {
            let (h, v) = input.receive().unwrap();
            assert!(h == 2 && v == n + round);
            a.start().unwrap();
            assert!(a.state().0 == 0);
            if round == 0 {
                a.restart()
            }
            assert!(a.write(v) && a.stop() && a.release());
            assert!(a.signal() == Notice::Queued);
            assert!(a.dispatch(|_, x| assert!(x == n + 1)) == (round == 1));
            assert!(a.state().0 == 1 && a.state().1 == Phase::Free);
        }
        input.remove(Id(1)).unwrap();
    }
    assert!(board::emit(&core::hint::black_box(*b"R15 PASS\n")));
    board::idle()
}
