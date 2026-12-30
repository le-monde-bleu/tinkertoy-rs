#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[path = "../../shared/alarm.rs"]
mod alarm;
use tt_modules::execution::Registry as Handlers;
type Dispatch = alarm::Nested<Handlers<3>, 1>;
fn events() -> Dispatch {
    Dispatch::new(Handlers([None, Some(control), Some(alarm::urgent)]))
}
extern "C" fn control() -> ! {
    tt_temperature::run(alarm::raise, |msg| tt_startup::write(msg));
    alarm::finish()
}
tt_startup::install!(crate::alarm::Driver);
