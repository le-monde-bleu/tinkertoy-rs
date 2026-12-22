//! Bind the two event applications to the legacy task table and service ABI.
#![forbid(unsafe_code)]
use super::{call, finish_event, require, send_packet};
use tinkertoy_rs::wire::decode;
use tt_actuator as actuator;
use tt_api::{Output, Sensor, Threshold, Valve};
use tt_monitor as monitor;
struct Port;
impl Output for Port {
    fn send(&mut self, bytes: &[u8]) -> bool {
        send_packet(bytes)
    }
}
impl Sensor for Port {
    fn moisture(&mut self) -> u32 {
        call(3, 0, 0)
    }
    fn post(&mut self, event: Threshold) {
        call(
            1,
            match event {
                Threshold::Dry => 2,
                Threshold::Wet => 3,
            },
            0,
        );
    }
    fn replace_reader(&mut self, next: Threshold) {
        let entry = match next {
            Threshold::Dry => reader,
            Threshold::Wet => reader_wet,
        };
        require(call(0, 1, entry as usize) == 0);
    }
}
impl Valve for Port {
    fn water(&mut self) -> u32 {
        call(3, 0, 0)
    }
    fn alert(&mut self) {
        call(1, 2, 0);
    }
    fn set_open(&mut self, open: bool) -> bool {
        call(if open { 6 } else { 7 }, 0, 0) != 0
    }
}
pub(super) extern "C" fn reader() {
    monitor::sample(&mut Port, Threshold::Dry);
    finish_event()
}
pub(super) extern "C" fn reader_wet() {
    monitor::sample(&mut Port, Threshold::Wet);
    finish_event()
}
pub(super) extern "C" fn dry() {
    monitor::notify(&mut Port, Threshold::Dry);
    finish_event()
}
pub(super) extern "C" fn wet() {
    monitor::notify(&mut Port, Threshold::Wet);
    finish_event()
}
pub(super) extern "C" fn open() {
    actuator::open(&mut Port);
    finish_event()
}
pub(super) extern "C" fn close() {
    actuator::close(&mut Port);
    finish_event()
}
pub(super) extern "C" fn alert() {
    actuator::alert(&mut Port);
    finish_event()
}
pub(super) fn entries(sensor: bool, idle: usize) -> [usize; 4] {
    if sensor {
        [idle, reader as usize, dry as usize, wet as usize]
    } else {
        [idle, open as usize, alert as usize, close as usize]
    }
}
pub(super) fn incoming(sensor: bool, bytes: [u8; 8], level: &mut u32) -> Option<u8> {
    let (kind, value) = decode(bytes)?;
    if sensor {
        *level = monitor::input(kind, value)?;
    } else {
        match actuator::input(kind, value)? {
            actuator::Input::Level(v) => *level = v,
            actuator::Input::Open => return Some(1),
            actuator::Input::Close => return Some(3),
        }
    }
    None
}
