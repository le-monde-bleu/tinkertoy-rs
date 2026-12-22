#![forbid(unsafe_code)]
use super::{call, finish_event, require, send_packet};
use tt_api::{Output, Sensor, Threshold};
use tt_monitor as monitor;
use tt_services::wire::decode;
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
pub(super) fn entries(idle: usize) -> [usize; 4] {
    [idle, reader as usize, dry as usize, wet as usize]
}
pub(super) fn incoming(bytes: [u8; 8], level: &mut u32) -> Option<u8> {
    let (kind, value) = decode(bytes)?;
    *level = monitor::input(kind, value)?;
    None
}
