#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../common/assembly.rs"]
mod assembly;
#[path = "../../common/events.rs"]
mod events;
mod system;

#[cfg(target_arch = "x86")]
#[path = "../../common/event_pc.rs"]
mod app;
#[cfg(target_arch = "arm")]
#[path = "../../common/event_arm.rs"]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/machine.rs"]
mod machine;
