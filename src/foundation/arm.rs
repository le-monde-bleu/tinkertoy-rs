//! Only the fixed board register map is addressable.
use core::ptr::{read_volatile, write_volatile};
pub(super) fn wait() {
    // SAFETY: this port executes at privileged thread level.
    unsafe { core::arch::asm!("wfi") }
}
#[derive(Clone, Copy)]
#[repr(usize)]
#[allow(dead_code)]
pub(super) enum Register {
    Console = 0x4000_c000,
    ConsoleFlags = 0x4000_c018,
    Data = 0x4000_d000,
    Flags = 0x4000_d018,
    Line = 0x4000_d02c,
    Control = 0x4000_d030,
    Mask = 0x4000_d038,
    Clear = 0x4000_d044,
    Enable = 0xe000_e100,
    Reload = 0xe000_e014,
    Current = 0xe000_e018,
    Timer = 0xe000_e010,

    VectorBase = 0xe000_ed08,
}
#[allow(unused_imports)]
pub(super) use Register::{Console as CONSOLE, Data as UART};
pub(super) fn reg(address: Register) -> u32 {
    // SAFETY: Register is a closed list of aligned board addresses.
    unsafe { read_volatile(address as usize as *const u32) }
}
pub(super) fn set(address: Register, v: u32) {
    // SAFETY: only the trusted board adapter selects registers and values.
    unsafe { write_volatile(address as usize as *mut u32, v) }
}
pub(super) fn send(port: Register, data: &[u8]) {
    let flags = match port {
        UART => Register::Flags,
        CONSOLE => Register::ConsoleFlags,
        _ => unreachable!(),
    };
    for b in data {
        while reg(flags) & 32 != 0 {}
        set(port, *b as u32)
    }
}
