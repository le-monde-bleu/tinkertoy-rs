use core::arch::asm;
extern "C" {
    static vectors: [u32; 49];
    static mut idt: [u64; 256];
}
/// # Safety
/// Called once with interrupts masked, before LIDT in boot.s.
pub unsafe fn configure() {
    // SAFETY: the linker supplies 49 immutable entries and 256 exclusive slots.
    initialize(unsafe { &vectors }, unsafe {
        &mut *core::ptr::addr_of_mut!(idt)
    })
}
fn initialize(entries: &[u32; 49], table: &mut [u64; 256]) {
    for (index, &entry) in entries.iter().enumerate() {
        let (n, flags) = match index {
            0..=31 => (index, 0x8f),
            48 => (255, 0xee),
            _ => (index, 0x8e),
        };
        table[n] = (entry & 65535) as u64 | 8 << 16 | flags << 40 | ((entry >> 16) as u64) << 48;
    }
}
#[cfg(dynamic)]
pub fn interrupts_enabled() -> bool {
    let flags: u32;
    // SAFETY: balanced flags read on the active kernel stack.
    unsafe { asm!("pushfd","pop {}",out(reg) flags) };
    flags & 512 != 0
}
#[allow(dead_code)]
pub fn wait_for_irq() {
    // SAFETY: same-privilege application tasks execute at CPL0.
    unsafe { asm!("hlt") }
}
pub fn stop() -> ! {
    loop {
        unsafe { asm!("cli", "hlt") }
    }
}
#[no_mangle]
extern "C" fn rust_eh_personality() {
    stop()
}
include!("mask.rs");

pub(super) const SVC: u32 = 255;
