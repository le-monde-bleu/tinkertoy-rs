//! LM3S811EVB composition root. Machine primitives stay in the private port.
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(not(route_interaction))]
use super::Schedule;
use super::{State, ROLE};
#[cfg(not(any(app_thermal, route_interaction)))]
use tinkertoy_rs::wire::*;
mod machine;
#[cfg(not(route_interaction))]
mod services;
#[cfg(all(feature = "print-probe", not(feature = "stack-exp")))]
#[allow(unused_imports)]
pub(super) use machine::print_test;
#[allow(unused_imports)]
pub(super) use machine::{base, blocked_reply, bottom, frame, output, service, stack_tops};
#[cfg(app_edge)]
pub(super) mod edge;
#[cfg(all(route_interaction, not(app_edge)))]
pub(super) mod interaction;
#[allow(unused_imports)]
#[cfg(not(route_interaction))]
pub(super) use services::{make_device, make_gateway, Device, Gateway};
use tinkertoy_rs::heap::HEADER;
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const THERMAL: u8 = 15;
const GATEWAY: u8 = 2;
// A closed event interface must be explicitly requested. The default ABI stays open.
#[cfg(route_fixed)]
const _: () = assert!((ROLE == ACTUATOR || ROLE == THERMAL) && !cfg!(route_replace));
#[cfg(route_replace)]
const _: () = assert!(ROLE == MONITOR || ROLE == ACTUATOR);
const COUNT: usize = if matches!(ROLE, GATEWAY | 3) { 4 } else { 1 };
const STACK: usize = 1024;
const STRIDE: usize = STACK + HEADER;
mod applications;
#[allow(unused_imports)]
pub(super) use applications::emit;
use applications::*;
#[forbid(unsafe_code)]
pub(super) extern "C" fn idle() -> ! {
    #[cfg(route_test)]
    {
        // Only in separate test images. Slot 3 is idle at startup.
        let entry = services::entries()[3];
        machine::require(call(0, 3, 1) == u32::MAX);
        machine::require(
            call(12, 3, 0)
                == if cfg!(any(route_replace, route_fixed)) {
                    u32::MAX
                } else {
                    0
                },
        );
        machine::require(call(0, 3, entry) == if cfg!(route_fixed) { u32::MAX } else { 0 });
        let marker = core::hint::black_box(*b"R11+");
        machine::require(emit(&marker));
    }
    loop {
        machine::wait()
    }
}
#[cfg(feature = "alloc")]
#[path = "../../shared/arena.rs"]
pub(super) mod arena;
