//! ARMv7-M exception ABI. Only the port can obtain live frame references.
use super::{require, Trap, Window};
use core::{
    arch::{asm, global_asm},
    ptr::{read_volatile, write_volatile},
};
global_asm!(include_str!("switch.s"), options(raw));
#[repr(C)]
struct Frame {
    saved: [u32; 8],
    args: [u32; 4],
    r12: u32,
    lr: u32,
    pc: u32,
    xpsr: u32,
}
pub(super) const F: usize = core::mem::size_of::<Frame>();
pub(super) const ALIGN: usize = 8;
type Region = Window<F, ALIGN>;
pub(super) fn ready() {}
extern "C" fn exit() -> ! {
    halt()
}
pub(super) unsafe fn frame(top: usize, entry: usize, w: Region) -> usize {
    let sp = top.checked_sub(F).unwrap();
    require(w.frame(sp));
    // SAFETY: the caller exclusively owns the fresh static task stack.
    let f = unsafe {
        let dst = sp as *mut Frame;
        dst.write_bytes(0, 1);
        &mut *dst
    };
    f.pc = entry as u32 & !1;
    f.lr = exit as usize as u32 | 1;
    f.xpsr = 1 << 24;
    sp
}
pub(super) unsafe fn decode(
    w: Region,
    sp: usize,
    vector: u32,
    rx: bool,
    timer: bool,
    policy: &impl super::Policy,
    current: usize,
) -> Option<(Trap, u32)> {
    // SAFETY: the port checked this PSP against the current task window.
    let f = unsafe { &mut *(sp as *mut Frame) };
    let code = match vector {
        15 if timer => return Some((Trap::Tick, 0)),
        22 if rx => return Some((Trap::Receive, 0)),
        11 if f.args[0] <= 255 => f.args[0] as u8,
        _ => return None,
    };
    // AAPCS32 cursor and words are read only above the exception frame.
    let cursor = f.args[1] as usize;
    f.args[0] = u32::MAX;
    if cursor % 4 != 0 || !w.payload(sp, cursor, 4) {
        return None;
    }
    let words = unsafe { read_volatile(cursor as *const u32) } as usize;
    if words % 4 != 0 || !w.payload(sp, words, 8) {
        return None;
    }
    let [arg, len] = unsafe { (words as *const [u32; 2]).read() };
    if code == 4 {
        // SAFETY: checked frame and cursor, tagged buffers originate in read_exact.
        if let Some(result) =
            unsafe { super::copy_reply(w, sp, arg as *mut u8, len as usize, policy, current) }
        {
            f.args[0] = result;
        } else if w.payload(sp, arg as usize, len as usize) {
            // SAFETY: send lends its initialized byte until return from SVC.
            send(UART, unsafe {
                core::slice::from_raw_parts(arg as *const u8, len as usize)
            });
            f.args[0] = len;
        }
        None
    } else {
        Some((Trap::Service(code), arg))
    }
}
pub(super) unsafe fn finish(sp: usize, r: Trap, value: u32) {
    if matches!(r, Trap::Service(_)) {
        // SAFETY: the same checked, suspended PSP as decode.
        unsafe { (*(sp as *mut Frame)).args[0] = value }
    }
}
pub(super) fn rx_ready() -> bool {
    reg(Register::Flags) & 16 == 0
}
pub(super) fn read_byte() -> Option<u8> {
    rx_ready().then(|| reg(UART) as u8)
}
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
pub(super) fn enable(receive: bool, periodic: bool) {
    // UART1 receive interrupt, exception 22. Keep SVC, SysTick and UART at equal priority.
    set(Register::Control, 0);
    set(Register::Line, 0x70);
    set(Register::Clear, 0x7ff);
    set(Register::Mask, if receive { 16 } else { 0 });
    set(Register::Control, 0x301);
    if receive {
        set(Register::Enable, 1 << 6);
    }
    if periodic {
        set(Register::Reload, 24999);
        set(Register::Current, 0);
        set(Register::Timer, 7);
    }
}
pub(crate) fn service(id: u32, words: [usize; 3]) -> u32 {
    // AAPCS32 integer va_list: r1 points to the cursor, not the first argument.
    let cursor = words.as_ptr();
    let ret: u32;
    // SAFETY: same SVC ABI. Read back the actual saved r4 before continuing.
    #[cfg(feature = "register-probe")]
    {
        let mut marker = 0x51ab_724du32;
        unsafe {
            asm!("svc 0", inout("r0") id=>ret, in("r1") &cursor, inout("r4") marker, clobber_abi("C"))
        }
        require(marker == 0x51ab_724d);
    }
    #[cfg(not(feature = "register-probe"))]
    unsafe {
        asm!("svc 0",inout("r0") id=>ret,in("r1") &cursor,clobber_abi("C"))
    }
    ret
}
pub(super) fn halt() -> ! {
    loop {
        core::hint::spin_loop()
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
pub(super) fn fatal() -> ! {
    send(CONSOLE, b"PANIC");
    halt()
}

pub(super) fn write(data: &[u8]) {
    send(UART, data)
}
pub(super) fn wait() {
    unsafe { asm!("wfi") }
}
