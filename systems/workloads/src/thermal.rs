#![no_std]
#![no_main]
#![forbid(unsafe_code)]
mod alarm;
extern "C" fn control() -> ! {
    assert_eq!(alarm::report(1, 79), None);
    tt_startup::write(b"THERMAL 79 NORMAL\n");
    assert_eq!(alarm::report(2, 80), Some(2));
    tt_startup::write(b"THERMAL 80 RESUMED\n");
    alarm::finish()
}
tt_startup::install!(crate::alarm::Driver);
