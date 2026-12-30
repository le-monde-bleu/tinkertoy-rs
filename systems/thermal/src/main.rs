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
    assert_eq!(alarm::report(1, 79), None);
    tt_startup::write(b"THERMAL 79 NORMAL\n");
    assert_eq!(alarm::report(2, 80), Some(2));
    tt_startup::write(b"THERMAL 80 RESUMED\n");
    alarm::finish()
}
tt_startup::install!(crate::alarm::Driver);
