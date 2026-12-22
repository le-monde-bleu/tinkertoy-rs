#![forbid(unsafe_code)]
use super::{child, send_packet, service, CHILD_LEVEL, CHILD_SIZE, COOPERATIVE};
use tt_api::{Output, Tasks};
use tt_lifecycle as lifecycle;
pub(super) struct Port;
impl Output for Port {
    fn send(&mut self, bytes: &[u8]) -> bool {
        send_packet(bytes)
    }
}
impl Tasks for Port {
    fn spawn_child(&mut self) -> Option<u32> {
        let id = service(8, [CHILD_SIZE, CHILD_LEVEL, child as usize]);
        if id == u32::MAX {
            return None;
        }
        if COOPERATIVE {
            service(9, [0; 3]);
        }
        Some(id)
    }
    fn block(&mut self) {
        service(10, [0; 3]);
    }
    fn wake(&mut self, id: u32) -> bool {
        service(11, [id as usize, 0, 0]) == 1
    }
}
pub(super) fn parent_body() {
    // Exercise rejection of an unregistered entry before invoking the application.
    super::require(service(8, [CHILD_SIZE, CHILD_LEVEL, 0]) == u32::MAX);
    super::require(lifecycle::parent(&mut Port).is_ok())
}
pub(super) fn child_body() {
    super::require(lifecycle::child(&mut Port).is_ok())
}
