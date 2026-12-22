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
            Watch::ForDry => super::reader,
            Watch::ForWet => super::reader_wet,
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
use application as monitor;
#[cfg(not(app_monitor))]
#[allow(unused_attributes, dead_code)]
#[path = "../../apps/monitor/src/lib.rs"]
mod monitor;
#[cfg(app_actuator)]
use application as actuator;
#[cfg(not(app_actuator))]
#[allow(unused_attributes, dead_code)]
#[path = "../../apps/actuator/src/lib.rs"]
mod actuator;
#[cfg(app_gateway)]
use application as gateway;
#[cfg(not(app_gateway))]
#[allow(unused_attributes, dead_code)]
#[path = "../../apps/gateway/src/lib.rs"]
mod gateway;

use tinkertoy_rs::app::{Actuator, Gateway, Monitor};
pub(crate) fn read(w: Watch) {
    monitor::App::read(&mut Port, w)
}
pub(crate) fn notify(w: Watch) {
    monitor::App::notify(&mut Port, w)
}
pub(crate) fn open() {
    actuator::App::open(&mut Port)
}
pub(crate) fn close() {
    actuator::App::close(&mut Port)
}
pub(crate) fn alert() {
    actuator::App::alert(&mut Port)
}
pub(crate) fn translate_frame(input: &[u8; 32], out: &mut [u8; 64]) -> Option<usize> {
    gateway::App::handle(input, out).filter(|n| *n <= out.len())
}
