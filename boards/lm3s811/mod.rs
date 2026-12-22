//! LM3S811EVB UARTs, timer and interrupt wiring. Single-core, privileged access.
use super::io::Serial;
use core::ptr::{read_volatile, write_volatile};
#[derive(Clone, Copy)]
#[repr(usize)]
enum Register {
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
    #[cfg(feature = "ram-vectors")]
    VectorBase = 0xe000_ed08,
}
use Register::{Console as CONSOLE, Data as UART};
fn reg(address: Register) -> u32 {
    unsafe { read_volatile(address as usize as *const u32) }
}
fn set(address: Register, v: u32) {
    unsafe { write_volatile(address as usize as *mut u32, v) }
}
fn send(port: Register, data: &[u8]) {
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
pub(super) fn configure(tick: bool) {
    // UART1 receive interrupt, exception 22. Keep SVC, SysTick and UART at equal priority.
    set(Register::Control, 0);
    set(Register::Line, 0x70);
    set(Register::Clear, 0x7ff);
    set(Register::Mask, 16);
    set(Register::Control, 0x301);
    set(Register::Enable, 1 << 6);
    if tick {
        set(Register::Reload, 24999);
        set(Register::Current, 0);
        set(Register::Timer, 7);
    }
}

pub(super) struct DataPort;
impl DataPort {
    pub(super) fn ready(self) -> bool {
        reg(Register::Flags) & 16 == 0
    }
}
impl Serial for DataPort {
    fn read(&mut self) -> Option<u8> {
        (reg(Register::Flags) & 16 == 0).then(|| reg(UART) as u8)
    }
    fn write(&mut self, bytes: &[u8]) {
        send(UART, bytes)
    }
    fn rx_irq(&mut self, enabled: bool) {
        set(Register::Mask, if enabled { 16 } else { 0 })
    }
}
pub(super) fn console(bytes: &[u8]) {
    send(CONSOLE, bytes)
}
#[cfg(feature = "ram-vectors")]
pub(super) mod vectors {
    use super::super::require;
    use super::*;
    use core::arch::asm;
    const VTOR: Register = Register::VectorBase;
    #[repr(C, align(256))]
    struct Table([AtomicU32; 64]);
    use core::sync::atomic::{AtomicU32, Ordering};
    static RAM: Table = Table([const { AtomicU32::new(0) }; 64]);
    extern "C" {
        fn fault();
        fn switch();
    }
    fn barrier() {
        unsafe { asm!("dsb", "isb") }
    }
    // Only the serialized exception path may modify the active table.
    pub(super) fn register(n: usize, handler: Option<unsafe extern "C" fn()>) -> bool {
        if !matches!(n, 11 | 14..=63) {
            return false;
        }
        RAM.0[n].store(handler.unwrap_or(fault) as usize as u32, Ordering::Relaxed);
        barrier();
        true
    }
    pub(crate) fn install() {
        let table = RAM.0.as_ptr();
        // Address zero is a valid flash address on this board. Read via LDR.
        for i in 0..64 {
            let word: u32;
            if i < 23 {
                unsafe { asm!("ldr {}, [{}]",out(reg) word,in(reg) i*4,options(readonly,nostack)) }
            } else {
                word = fault as usize as u32
            }
            RAM.0[i].store(word, Ordering::Relaxed);
        }
        barrier();
        set(VTOR, table as u32);
        barrier();
        assert_eq!(reg(VTOR), table as u32);
        require(register(11, None));
        assert_eq!(RAM.0[11].load(Ordering::Relaxed), fault as usize as u32);
        require(register(11, Some(switch)));
    }
}

pub(crate) const TIMER: u32 = 15;
pub(crate) const UART_VECTOR: u32 = 22;
