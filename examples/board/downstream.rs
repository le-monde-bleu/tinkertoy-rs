//! Typed operations for application crates. The existing service allowlist
//! still checks all handler replacements.
#![forbid(unsafe_code)]
use super::*;
use tinkertoy_rs::app::{SensorPort, ValvePort};
struct Port;
impl SensorPort for Port {
    fn level(&self) -> u32 {
        call(3, 0, 0)
    }
    fn post(&mut self, watch: Watch) {
        call(
            1,
            match watch {
                Watch::ForDry => 2,
                Watch::ForWet => 3,
            },
            0,
        );
    }
    fn report(&mut self, watch: Watch) -> bool {
        emit(&message(
            match watch {
                Watch::ForDry => DRY,
                Watch::ForWet => WET,
            },
            0,
        ))
    }
    fn watch(&mut self, watch: Watch) {
        let entry = match watch {
            Watch::ForDry => reader,
            Watch::ForWet => reader_wet,
        };
        call(0, 1, entry as usize);
    }
}
impl ValvePort for Port {
    fn water(&self) -> u32 {
        call(3, 0, 0)
    }
    fn set(&mut self, open: bool) -> bool {
        call(if open { 6 } else { 7 }, 0, 0) != 0
    }
    fn alert(&mut self) {
        call(1, 2, 0);
    }
    fn acknowledge(&mut self) {
        emit(&message(ACK, 0));
    }
    fn empty(&mut self) {
        emit(&message(EMPTY, 0));
    }
}
#[cfg(app_monitor)]
use tinkertoy_rs::app::Monitor;
#[cfg(app_monitor)]
pub(crate) extern "C" fn reader() {
    application::App::read(&mut Port, Watch::ForDry)
}
#[cfg(app_monitor)]
pub(crate) extern "C" fn reader_wet() {
    application::App::read(&mut Port, Watch::ForWet)
}
#[cfg(app_monitor)]
pub(crate) extern "C" fn dry() {
    application::App::notify(&mut Port, Watch::ForDry)
}
#[cfg(app_monitor)]
pub(crate) extern "C" fn wet() {
    application::App::notify(&mut Port, Watch::ForWet)
}
#[cfg(app_actuator)]
use tinkertoy_rs::app::Actuator;
#[cfg(app_actuator)]
pub(crate) extern "C" fn open() {
    application::App::open(&mut Port)
}
#[cfg(app_actuator)]
pub(crate) extern "C" fn close() {
    application::App::close(&mut Port)
}
#[cfg(app_actuator)]
pub(crate) extern "C" fn alert() {
    application::App::alert(&mut Port)
}
