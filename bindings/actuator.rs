#![forbid(unsafe_code)]
use super::{call, finish_event, send_packet};
use tt_actuator as actuator;
use tt_api::{Output, Valve};
use tt_services::wire::decode;
struct Port;
impl Output for Port {
    fn send(&mut self, bytes: &[u8]) -> bool {
        send_packet(bytes)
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
pub(super) fn entries(idle: usize) -> [usize; 4] {
    [idle, open as usize, alert as usize, close as usize]
}
pub(super) fn incoming(bytes: [u8; 8], level: &mut u32) -> Option<u8> {
    let (kind, value) = decode(bytes)?;
    match actuator::input(kind, value)? {
        actuator::Input::Level(v) => *level = v,
        actuator::Input::Open => return Some(1),
        actuator::Input::Close => return Some(3),
    }
    None
}
