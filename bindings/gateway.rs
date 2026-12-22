#![forbid(unsafe_code)]
use super::{receive_packet, send_packet};
use tt_api::{Output, Packets};
use tt_gateway as gateway;
struct Port;
impl Output for Port {
    fn send(&mut self, bytes: &[u8]) -> bool {
        send_packet(bytes)
    }
}
impl Packets for Port {
    fn receive(&mut self, frame: &mut [u8; 32]) -> bool {
        receive_packet(frame)
    }
}
pub(super) extern "C" fn translator() -> ! {
    gateway::run(&mut Port)
}
