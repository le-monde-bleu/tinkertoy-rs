use core::arch::asm;
extern "C" {
    static vectors: [u32; 49];
    static mut idt: [u64; 256];
}
pub fn out(port: u16, value: u8) {
    unsafe { asm!("out dx,al",in("dx")port,in("al")value) }
}
pub fn write(bytes: &[u8]) {
    for &b in bytes {
        out(0x3f8, b)
    }
}
#[cfg(not(lifecycle))]
pub fn input(port: u16) -> u8 {
    let b: u8;
    unsafe { asm!("in al,dx",in("dx")port,out("al")b) }
    b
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
    // Remap both 8259s, enable IRQ0 and COM1 and program PIT channel 0 at ~100 Hz.
    for (port, byte) in [
        (0x20, 17),
        (0xa0, 17),
        (0x21, 32),
        (0xa1, 40),
        (0x21, 4),
        (0xa1, 2),
        (0x21, 1),
        (0xa1, 1),
        (0xa1, 255),
        (0x21, 238),
        (0x3fb, 3),
        (0x3fc, 11),
        (0x3f9, 1),
        (0x43, 0x36),
        (0x40, 0x9c),
        (0x40, 0x2e),
    ] {
        out(port, byte)
    }
}
#[cfg(dynamic)]
pub fn interrupts_enabled() -> bool {
    let flags: u32;
    // SAFETY: balanced flags read on the active kernel stack.
    unsafe { asm!("pushfd","pop {}",out(reg) flags) };
    flags & 512 != 0
}
#[cfg(any(tt_open, monitor, actuator, thermal, gateway, sampler, pipeline, lifecycle))]
pub fn wait_for_irq() {
    // SAFETY: same-privilege application tasks execute at CPL0.
    unsafe { asm!("hlt") }
}
pub fn stop() -> ! {
    loop {
        unsafe { asm!("cli", "hlt") }
    }
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    fatal()
}
// The serial panic handler never formats PanicInfo. Keep checks in release
// builds without embedding each predicate and its source location.
#[cold]
#[inline(never)]
pub fn fatal() -> ! {
    write(b"PANIC");
    stop()
}
#[no_mangle]
extern "C" fn rust_eh_personality() {
    stop()
}
