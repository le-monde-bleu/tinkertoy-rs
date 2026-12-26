//! Trusted ARM entry points. Interrupts serialize access to STATE and saved frames.
use super::{exit, State, COUNT, STACK, STRIDE};
#[cfg(not(tt_open))]
use super::{ACTUATOR, GATEWAY, MONITOR, ROLE};
use core::{
    arch::{asm, global_asm},
    mem::MaybeUninit,
    ptr::{addr_of_mut, read_volatile, write_volatile},
};
use tinkertoy_rs::{
    heap::{Heap, HEADER},
    memory::*,
    runtime::*,
    task::*,

};
#[cfg(not(tt_open))]
use tinkertoy_rs::wire::message;
#[cfg(tt_open)]
type Window = tt_startup::Window<{core::mem::size_of::<Frame>()},8>;
#[cfg(not(tt_open))]
type Window = tinkertoy_rs::port::Stack<STACK, { core::mem::size_of::<Frame>() }, 8>;
#[inline(always)]
fn window(id: usize) -> Window {
    require(id < COUNT);
    #[cfg(tt_open)]
    return super::window(bottom(), id);
    #[cfg(not(tt_open))]
    Window::new(base(id))
}
#[inline(always)]
fn slot(sp: usize) -> usize {
    #[cfg(tt_open)]
    return super::slot(sp.wrapping_sub(bottom()));
    #[cfg(not(tt_open))]
    { sp.wrapping_sub(bottom()) / STRIDE }
}
#[inline(always)]
pub(super) fn frame_valid(id: usize, sp: usize) -> bool {
    window(id).frame(sp)
}
#[inline(always)]
pub(super) fn payload(id: usize, sp: usize, p: usize, n: usize) -> bool {
    window(id).payload(sp, p, n)
}
pub(super) fn wait() {
    unsafe { asm!("wfi") }
}
pub(super) fn full() {
    send(CONSOLE, b"FULL")
}
pub(super) fn rx_ready() -> bool {
    reg(Register::Flags) & 16 == 0
}
pub(super) fn read_byte() -> Option<u8> {
    rx_ready().then(|| reg(UART) as u8)
}
pub(super) fn arm_rx(pending: bool) {
    set(Register::Mask, if pending { 16 } else { 0 })
}
#[cfg(all(feature = "print-probe", not(feature = "stack-exp")))]
pub(crate) fn print_test() -> i32 {
    extern "C" {
        fn compare_print() -> i32;
    }
    // SAFETY: the C test is linked only by the print-probe harness.
    unsafe { compare_print() }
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
    #[cfg(feature = "ram-vectors")]
    VectorBase = 0xe000_ed08,
}
use Register::{Console as CONSOLE, Data as UART};
pub(crate) fn base(id: usize) -> usize {
    #[cfg(tt_open)]
    return bottom() + super::offset(id);
    #[cfg(not(tt_open))]
    { bottom() + id * STRIDE }
}
/// Only called in boot, before a PSP can point into the arena. Release
/// the unique arena borrow before writing any execution frame.
#[cfg(not(tt_open))]
pub(crate) fn stack_tops() -> [usize; COUNT] {
    let arena = unsafe {
        core::slice::from_raw_parts_mut(addr_of_mut!(SPACE).cast::<u8>(), STRIDE * COUNT)
    };
    let mut heap = Heap::<Constant<8>>::new(arena).unwrap();
    core::array::from_fn(|_| {
        let region = heap.allocate_fixed::<STACK>().unwrap();
        addr_of_mut!(SPACE) as usize + region.offset() + STACK
    })
}
global_asm!(include_str!("switch.s"), options(raw));

#[repr(align(8))]
struct Space([u8; ARENA]);
#[cfg(tt_open)]
const ARENA: usize = super::BYTES;
#[cfg(not(tt_open))]
const ARENA: usize = STRIDE * COUNT;
#[link_section = ".stacks"]
static mut SPACE: MaybeUninit<Space> = MaybeUninit::uninit();
pub(crate) fn bottom() -> usize {
    addr_of_mut!(SPACE) as usize + HEADER
}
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
fn configure() {
    // UART1 receive interrupt, exception 22. Keep SVC, SysTick and UART at equal priority.
    set(Register::Control, 0);
    set(Register::Line, 0x70);
    set(Register::Clear, 0x7ff);
    #[cfg(tt_open)]
    let receive = super::RX;
    #[cfg(not(tt_open))]
    let receive = true;
    set(Register::Mask, if receive { 16 } else { 0 });
    set(Register::Control, 0x301);
    set(Register::Enable, 1 << 6);
    #[cfg(tt_open)]
    let periodic = super::TIMER;
    #[cfg(not(tt_open))]
    let periodic = ROLE == MONITOR && !cfg!(feature = "stack-exp");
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
    unsafe { asm!("svc 0",inout("r0") id=>ret,in("r1") &cursor,clobber_abi("C")) }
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
fn fatal() -> ! {
    send(CONSOLE, b"PANIC");
    halt()
}

pub(crate) fn frame(top: usize, entry: usize) -> usize {
    let ptr = top.checked_sub(core::mem::size_of::<Frame>()).unwrap();
    require(frame_valid(if COUNT == 1 { 0 } else { slot(ptr) }, ptr));
    // SAFETY: exclusive fresh or suspended stack. All-zero u32 fields are valid.
    let dst = ptr as *mut Frame;
    let f = unsafe {
        dst.write_bytes(0, 1);
        &mut *dst
    };
    f.pc = entry as u32 & !1;
    f.lr = exit as usize as u32 | 1;
    f.xpsr = 1 << 24;
    ptr
}

fn user_word(sp: usize, ptr: usize) -> Option<u32> {
    if ptr % 4 != 0 || !user_region(sp, ptr, 4) {
        return None;
    }
    // SAFETY: aligned word above the current exception frame, within this task.
    Some(unsafe { read_volatile(ptr as *const u32) })
}
pub(super) fn require(ok: bool) {
    if !ok {
        fatal()
    }
}

fn user_region(sp: usize, ptr: usize, len: usize) -> bool {
    payload(if COUNT == 1 { 0 } else { slot(sp) }, sp, ptr, len)
}
pub(crate) fn output(r: Request, f: &mut Frame) {
    let [_, ptr, len, _] = f.args;
    let (ptr, len) = (ptr as usize, len as usize);
    let sp = f as *mut Frame as usize;

    #[cfg(not(feature = "stack-exp"))]
    if r == Request::Service(5) {
        f.reply(print::service(sp, ptr, len).unwrap_or(u32::MAX));
        return;
    }
    if r == Request::Service(4) && user_region(sp, ptr, len) {
        send(UART, unsafe {
            core::slice::from_raw_parts(ptr as *const u8, len)
        });
        f.reply(len as u32);
    } else {
        f.reply(u32::MAX)
    }
}

#[cfg(not(feature = "stack-exp"))]
mod print {
    use super::*;
    use tinkertoy_rs::print::{kvprintf, Arguments};
    extern "C" {
        static __flash_end: u8;
    }
    struct List {
        sp: usize,
        next: usize,
    }
    impl Arguments for List {
        fn word(&mut self) -> Option<u32> {
            let v = user_word(self.sp, self.next)?;
            self.next += 4;
            Some(v)
        }
        fn string(&self, address: u32, limit: Option<usize>) -> Option<&[u8]> {
            let start = address as usize;
            let end = if user_region(self.sp, start, 0) {
                #[cfg(tt_open)]
                { let i = slot(self.sp); base(i) + super::super::size(i) }
                #[cfg(not(tt_open))]
                { base((self.sp - bottom()) / STRIDE) + STACK }
            } else if start >= 92 && start < core::ptr::addr_of!(__flash_end) as usize {
                core::ptr::addr_of!(__flash_end) as usize
            } else {
                return None;
            };
            let n = (end - start).min(limit.unwrap_or(4097)).min(4097);
            // Flash is immutable. PSP is suspended throughout SVC and excludes the saved frame.
            let bytes = unsafe { core::slice::from_raw_parts(start as *const u8, n) };
            let len = bytes
                .iter()
                .position(|&b| b == 0)
                .or_else(|| limit.filter(|&k| k <= n))?;
            Some(&bytes[..len])
        }
    }
    // Keep the formatter and its scratch buffers off unrelated IRQ paths.
    #[inline(never)]
    pub(crate) fn service(sp: usize, format: usize, cursor: usize) -> Option<u32> {
        let memory = List {
            sp,
            next: user_word(sp, cursor)? as usize,
        };
        let fmt = memory.string(format as u32, None)?;
        let mut args = List { ..memory };
        kvprintf(fmt, &mut args, |byte| send(CONSOLE, &[byte]))
            .ok()
            .map(|n| n as u32)
    }
}

/// Only invoked by the trusted dispatcher while the receiver is blocked.
#[inline(always)]
pub(super) fn drain(receiver: Receiver<'_>, current: usize, f: &mut Frame) {
    let (owner, saved, addr, len) = receiver.destination();
    require(payload(owner, saved, addr, len));
    // SAFETY: the runtime exclusively lends the registered destination until
    // drain_into returns. No task can resume inside this interrupt.
    let bytes = unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
    if receiver
        .drain_into(bytes, read_byte)
        .unwrap_or_else(|_| fatal())
        .is_some()
    {
        if owner == current {
            f.reply(len as u32)
        } else {
            // SAFETY: distinct stack from f, checked above, still suspended.
            unsafe { (*(saved as *mut Frame)).reply(len as u32) }
        }
    }
}
static mut STATE: MaybeUninit<State> = MaybeUninit::uninit();
#[no_mangle]
extern "C" fn boot() -> usize {
    // Boot runs once in SVC. No equal-priority exception can enter concurrently.
    let (state, sp) = super::super::init();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) }
    #[cfg(feature = "ram-vectors")]
    vectors::install();
    configure();
    // The controller can reply immediately after seeing the stack address.
    // Changing PL011 FEN afterwards would flush the first received byte.
    #[cfg(not(tt_open))]
    if matches!(ROLE, MONITOR | ACTUATOR | super::THERMAL) {
        send(UART, &message(ROLE as u16, bottom() as u32));
    } else if ROLE == GATEWAY && cfg!(feature = "stack-exp") {
        for id in 0..COUNT {
            send(UART, &message(2, base(id) as u32));
        }
    }
    sp
}
#[no_mangle]
extern "C" fn handle(sp: usize, exception: u32) -> usize {
    require(frame_valid(if COUNT == 1 { 0 } else { slot(sp) }, sp));
    // The single core serializes these handlers. Only the current stack is borrowed.
    let state = unsafe { (*addr_of_mut!(STATE)).assume_init_mut() };
    let f = unsafe { &mut *(sp as *mut Frame) };
    let r = identify(exception, f.args[0]);
    if let Request::Service(code) = r {
        let n = match code {
            2 | 6 | 7 | 9 | 10 => 0,
            1 | 11 | 12 => 1,
            8 => 3,
            _ => 2,
        };
        if n > 0 {
            let cursor = f.args[1] as usize;
            let Some(words) = user_word(sp, cursor) else {
                f.reply(u32::MAX);
                return sp;
            };
            let words = words as usize;
            if !user_region(sp, words, 4 * n) || words % 4 != 0 {
                f.reply(u32::MAX);
                return sp;
            }
            // SAFETY: checked the entire aligned argument range once.
            let args = unsafe { core::slice::from_raw_parts(words as *const u32, n) };
            // Three words at most. A variable-length memcpy costs an extra
            // 32 bytes of MSP on the Cortex-M3 size-optimized build.
            match args {
                [a] => f.args[1] = *a,
                [a, b] => [f.args[1], f.args[2]] = [*a, *b],
                [a, b, c] => [f.args[1], f.args[2], f.args[3]] = [*a, *b, *c],
                _ => unreachable!(),
            }
        }
    }
    dispatch_with(
        state,
        f,
        r,
        sp,
        |state: &mut State, _prev, next: &mut usize| {
            if *next & 7 != 0 {
                *next = super::super::sibling(state, *next)
            }
        },
    )
}

#[cfg(feature = "ram-vectors")]
mod vectors {
    use super::*;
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
    pub(super) fn install() {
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
