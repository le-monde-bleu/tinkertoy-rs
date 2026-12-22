//! PC board. PIC, PIT, COM1 data and COM2 host notification.
use super::{cpu, io::Serial};
use core::arch::asm;
use cpu::stop;
fn out(port: u16, value: u8) {
    unsafe { asm!("out dx,al",in("dx")port,in("al")value) }
}
pub fn write(bytes: &[u8]) {
    for &b in bytes {
        out(0x3f8, b)
    }
}
fn input(port: u16) -> u8 {
    let b: u8;
    unsafe { asm!("in al,dx",in("dx")port,out("al")b) }
    b
}

pub struct Com;
impl Com {
    pub fn ready(self) -> bool {
        input(0x3fd) & 1 != 0
    }
}
impl Serial for Com {
    fn read(&mut self) -> Option<u8> {
        Com.ready().then(|| input(0x3f8))
    }
    fn write(&mut self, bytes: &[u8]) {
        write(bytes)
    }
    fn rx_irq(&mut self, enabled: bool) {
        out(0x3f9, enabled as u8)
    }
}
pub fn signal_ready() {
    out(0x2f8, b'R')
}
pub fn ack() {
    out(0x20, 32)
}
pub fn ack_slave() {
    out(0xa0, 32)
}
pub fn mask(timer: bool, serial: bool) {
    out(0x21, !(timer as u8 | ((serial as u8) << 4)))
}
/// Program the board once after the CPU has prepared its IDT.
pub fn configure() {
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

pub(crate) const TIMER: u32 = 32;
pub(crate) const UART_VECTOR: u32 = 36;
