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
pub fn input(port: u16) -> u8 {
    let b: u8;
    unsafe { asm!("in al,dx",in("dx")port,out("al")b) }
    b
}
/// # Safety
/// Called once with interrupts masked, before LIDT in boot.s.
pub unsafe fn configure(rx: bool, timer: bool) {
    // SAFETY: the linker supplies 49 immutable entries and 256 exclusive slots.
    initialize(rx, timer, unsafe { &vectors }, unsafe {
        &mut *core::ptr::addr_of_mut!(idt)
    })
}
fn initialize(rx: bool, timer: bool, entries: &[u32; 49], table: &mut [u64; 256]) {
    for (index, &entry) in entries.iter().enumerate() {
        let (n, flags) = match index {
            0..=31 => (index, 0x8f),
            48 => (255, 0xee),
            _ => (index, 0x8e),
        };
        table[n] = (entry & 65535) as u64 | 8 << 16 | flags << 40 | ((entry >> 16) as u64) << 48;
    }
    // Remap both 8259s, keep all IRQs masked until the machine has live frames.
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
        (0x21, 255),
        (0x3fb, 3),
        (0x3fc, 11),
    ] {
        out(port, byte)
    }
    if rx {
        out(0x3f9, 1);
    }
    if timer {
        out(0x43, 0x36);
        out(0x40, 0x9c);
        out(0x40, 0x2e);
    }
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
