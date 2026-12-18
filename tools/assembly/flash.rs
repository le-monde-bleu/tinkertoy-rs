#![no_std]
#![no_main]
use tinkertoy_rs::{
    schedule_profile,
    scheduler::{assembly::*, Multi},
};
type Raw = Multi<4, 4, true>;
#[cfg(shared)]
struct ViaEnum;
#[cfg(shared)]
impl<E: Signal> Handler<Raw, E> for ViaEnum {
    fn run(s: &mut Raw, e: E) -> Outcome {
        s.handle(e.event())
    }
}
#[cfg(shared)]
schedule_profile!(Config{Create=>ViaEnum,Tick=>Countdown<ViaEnum>});
#[cfg(ignore_tick)]
schedule_profile!(Config {Create=>Standard,Tick=>Ignore});
#[cfg(minimal)]
schedule_profile!(Config {Create=>Standard});
#[cfg(any(unused, used))]
schedule_profile!(Config {Create=>Standard, Tick=>Countdown<Standard>});
#[cfg(raw)]
type App = Raw;
#[cfg(not(raw))]
type App = Assembler<Raw, Config>;
#[no_mangle]
pub fn probe(s: &mut App, id: usize, level: usize) -> usize {
    #[cfg(any(used, ignore_tick, shared))]
    if id == usize::MAX {
        return s.send(Tick).unwrap_or(None).unwrap_or(99);
    }
    #[cfg(raw)]
    let next = s.handle(tinkertoy_rs::scheduler::Event::Create(id, level));
    #[cfg(not(raw))]
    let next = s.send(Create(id, level));
    next.unwrap_or(None).unwrap_or(99)
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
