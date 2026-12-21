//! Only this board adapter touches raw registers, stacks and memory.
#![deny(unsafe_op_in_unsafe_fn)]
use super::{Schedule, State, ROLE};
use core::{
    arch::{asm, global_asm},
    mem::MaybeUninit,
    ptr::{addr_of_mut, read_volatile, write_volatile},
};
#[cfg(not(route_fixed))]
use tinkertoy_rs::events::Registry;
use tinkertoy_rs::{
    heap::{Heap, HEADER},
    memory::*,
    runtime::*,
    task::*,
    wire::*,
};
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const GATEWAY: u8 = 2;
// A closed event interface must be explicitly requested. The default ABI stays open.
#[cfg(route_fixed)]
const _: () = assert!(ROLE == ACTUATOR && !cfg!(route_replace));
#[cfg(route_replace)]
const _: () = assert!(ROLE == MONITOR || ROLE == ACTUATOR);
const COUNT: usize = if matches!(ROLE, GATEWAY | 3) { 4 } else { 1 };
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
const STACK: usize = 1024;
const STRIDE: usize = STACK + HEADER;
pub(super) fn base(id: usize) -> usize {
    bottom() + id * STRIDE
}
/// Only called in boot, before a PSP can point into the arena. Release
/// the unique arena borrow before writing any execution frame.
pub(super) fn stack_tops() -> [usize; COUNT] {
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
struct Space([u8; STRIDE * COUNT]);
#[link_section = ".stacks"]
static mut SPACE: MaybeUninit<Space> = MaybeUninit::uninit();
pub(super) fn bottom() -> usize {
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
    set(Register::Mask, 16);
    set(Register::Control, 0x301);
    set(Register::Enable, 1 << 6);
    if ROLE == MONITOR && !cfg!(feature = "stack-exp") {
        set(Register::Reload, 24999);
        set(Register::Current, 0);
        set(Register::Timer, 7);
    }
}
fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
pub(super) fn service(id: u32, words: [usize; 3]) -> u32 {
    // AAPCS32 integer va_list: r1 points to the cursor, not the first argument.
    let cursor = words.as_ptr();
    let ret: u32;
    unsafe { asm!("svc 0",inout("r0") id=>ret,in("r1") &cursor,clobber_abi("C")) }
    ret
}
pub(super) fn emit(bytes: &[u8]) -> bool {
    call(4, bytes.as_ptr() as usize, bytes.len()) == bytes.len() as u32
}
extern "C" fn exit() -> ! {
    call(2, 0, 0);
    halt()
}
pub(super) extern "C" fn idle() -> ! {
    #[cfg(route_test)]
    {
        // Only in separate test images. Slot 3 is idle at startup.
        let entry = entries()[3];
        require(call(0, 3, 1) == u32::MAX);
        require(
            call(12, 3, 0)
                == if cfg!(any(route_replace, route_fixed)) {
                    u32::MAX
                } else {
                    0
                },
        );
        require(call(0, 3, entry) == if cfg!(route_fixed) { u32::MAX } else { 0 });
        let marker = core::hint::black_box(*b"R11+");
        require(emit(&marker));
    }
    loop {
        unsafe { asm!("wfi") }
    }
}
extern "C" fn reader() {
    if Watch::ForDry.sample(call(3, 0, 0)).is_some() {
        call(1, 2, 0);
    }
}
extern "C" fn reader_wet() {
    if Watch::ForWet.sample(call(3, 0, 0)).is_some() {
        call(1, 3, 0);
    }
}
extern "C" fn dry() {
    if emit(&message(DRY, 0)) {
        call(0, 1, reader_wet as usize);
    }
}
extern "C" fn wet() {
    if emit(&message(WET, 0)) {
        call(0, 1, reader as usize);
    }
}
extern "C" fn open() {
    #[cfg(route_test)]
    require(call(12, 1, 0) == u32::MAX);
    if call(3, 0, 0) == 0 {
        call(1, 2, 0);
    } else {
        call(6, 0, 0);
    }
}
extern "C" fn close() {
    if call(7, 0, 0) != 0 {
        emit(&message(ACK, 0));
    }
}
extern "C" fn alert() {
    emit(&message(EMPTY, 0));
}
extern "C" fn translator() -> ! {
    let mut input = [0u8; 32];
    let mut output = [0u8; 64];
    loop {
        if call(3, input.as_mut_ptr() as usize, 32) == 32 {
            if let Some(n) = translate(&input, &mut output) {
                emit(&output[..n]);
            }
        }
    }
}
fn halt() -> ! {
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

pub(super) fn frame(top: usize, entry: usize) -> usize {
    let ptr = top.checked_sub(core::mem::size_of::<Frame>()).unwrap();
    require(ptr >= bottom() && top <= base(COUNT - 1) + STACK && top % 8 == 0);
    if COUNT > 1 {
        require((ptr - bottom()) / STRIDE == (top - 1 - bottom()) / STRIDE);
    }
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

pub(super) struct Device {
    scheduler: Schedule,
    #[cfg(not(route_fixed))]
    handlers: Registry<4>,
    ticks: u16,
    level: u32,
    gate: Gate,
    buf: [u8; 8],
    pos: usize,
}
impl Device {
    #[inline]
    fn lookup(&self, id: Id) -> Option<usize> {
        #[cfg(route_fixed)]
        {
            entries().get(id.0 as usize).copied()
        }
        #[cfg(not(route_fixed))]
        {
            self.handlers.lookup(id)
        }
    }
    pub(super) fn start(&self, id: Id, top: usize) -> usize {
        frame(top, self.lookup(id).unwrap())
    }
    pub(super) fn post(&mut self, id: Id, sp: usize) -> usize {
        let Some(entry) = self.lookup(id) else {
            return sp;
        };
        self.post_bound(id, entry, sp)
    }
    fn post_bound(&mut self, id: Id, entry: usize, sp: usize) -> usize {
        match self.scheduler.post(id, sp) {
            Ok(Some(event)) if event == id => frame(sp, entry),
            Ok(Some(event)) => self.start(event, sp),
            Ok(None) => sp,
            Err(_) => {
                send(CONSOLE, b"FULL");
                sp
            }
        }
    }
}
impl Mapper<Frame> for Device {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        let [_, a, b, _] = f.args;
        #[cfg(route_fixed)]
        let _ = b;
        match r {
            Request::Tick if ROLE == MONITOR => {
                // Compare before increment so the common path need not
                // narrow the sum to u16 before testing the period.
                if self.ticks == 5000 - 1 {
                    self.ticks = 0;
                    return self.post(Id(1), sp);
                }
                self.ticks += 1;
            }
            Request::Receive => {
                while reg(Register::Flags) & 16 == 0 {
                    self.buf[self.pos] = reg(UART) as u8;
                    self.pos += 1;
                    if self.pos == 8 {
                        self.pos = 0;
                        match decode(self.buf) {
                            Some((MOISTURE, v)) if ROLE == MONITOR => self.level = v,
                            Some((WATER, v)) if ROLE == ACTUATOR => self.level = v,
                            Some((kind @ (DRY | WET), _)) if ROLE == ACTUATOR => {
                                let target = self.post(Id(if kind == DRY { 1 } else { 3 }), sp);
                                if target != sp {
                                    return target;
                                }
                            }
                            _ => {}
                        }
                    }
                }
            }
            #[cfg(route_fixed)]
            Request::Service(0) => f.reply(u32::MAX),
            #[cfg(not(route_fixed))]
            Request::Service(0) if ROLE != GATEWAY => {
                let allowed = if ROLE == MONITOR {
                    [
                        reader as usize,
                        reader_wet as usize,
                        dry as usize,
                        wet as usize,
                    ]
                } else {
                    [
                        open as usize,
                        close as usize,
                        alert as usize,
                        alert as usize,
                    ]
                };
                let ok = a < 4
                    && allowed.contains(&(b as usize))
                    && self.handlers.register(Id(a as u8), b as usize).is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            #[cfg(any(route_fixed, route_replace))]
            Request::Service(12) => f.reply(u32::MAX),
            #[cfg(not(any(route_fixed, route_replace)))]
            Request::Service(12) => {
                let ok = a < 4
                    && self
                        .handlers
                        .unregister(Id(a as u8), |id| self.scheduler.busy(id))
                        .is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            Request::Service(1) => {
                let Some(id) = Id::service(a) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                let Some(entry) = self.lookup(id) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                f.reply(0);
                return self.post_bound(id, entry, sp);
            }
            Request::Service(2) => {
                let (parent, next) = self.scheduler.complete().unwrap();
                // Return a plan so a sibling never overwrites the live &mut Frame.
                return parent | next.map_or(0, |id| id.0 as usize);
            }
            Request::Service(3) => f.reply(self.level),
            Request::Service(n @ (6 | 7)) if ROLE == ACTUATOR => {
                f.reply(self.gate.set(n == 6) as u32)
            }
            _ => output(r, f),
        }
        sp
    }
}

fn user_word(sp: usize, ptr: usize) -> Option<u32> {
    if ptr % 4 != 0 || !user_region(sp, ptr, 4) {
        return None;
    }
    // SAFETY: aligned word above the current exception frame, within this task.
    Some(unsafe { read_volatile(ptr as *const u32) })
}
fn require(ok: bool) {
    if !ok {
        fatal()
    }
}
fn valid(addr: usize, n: usize) -> bool {
    addr >= bottom()
        && addr
            .checked_add(n)
            .is_some_and(|end| end <= base(COUNT - 1) + STACK)
}
fn user_region(sp: usize, ptr: usize, len: usize) -> bool {
    if ptr < sp + core::mem::size_of::<Frame>() || !valid(ptr, len) {
        return false;
    }
    // valid() already checks the only stack end on single-stack devices.
    if COUNT == 1 {
        return true;
    }
    let slot = (sp - bottom()) / STRIDE;
    ptr + len <= base(slot) + STACK
}
pub(super) fn output(r: Request, f: &mut Frame) {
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
                base((self.sp - bottom()) / STRIDE) + STACK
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
    pub(super) fn service(sp: usize, format: usize, cursor: usize) -> Option<u32> {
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
pub(super) struct Gateway(pub(super) Workers);
impl Mapper<Frame> for Gateway {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let w = &mut self.0;
        let id = w.current();
        let sp = f as *mut Frame as usize;
        require(sp >= base(id) && sp + 64 <= base(id) + STACK);
        w.threads[id].stack.save(sp);
        match r {
            Request::Service(3) => {
                let addr = f.args[1] as usize;
                let n = f.args[2] as usize;
                if addr >= sp + 64
                    && addr
                        .checked_add(n)
                        .is_some_and(|end| end <= base(id) + STACK)
                    && w.block(addr, n).is_some()
                {
                    // The result is committed only when the last byte arrives.
                    f.reply(0);
                } else {
                    f.reply(u32::MAX)
                }
            }
            Request::Receive => {}
            _ => output(r, f),
        }
        // Drain only while a receiver owns a buffer. Mask RX until a thread blocks.
        while let Some(receiver) = w.receiver() {
            if reg(Register::Flags) & 16 != 0 {
                break;
            }
            let (owner, saved, addr, len) = receiver.destination();
            require(
                saved >= base(owner)
                    && saved <= base(owner) + STACK - 64
                    && addr >= saved + 64
                    && addr
                        .checked_add(len)
                        .is_some_and(|end| end <= base(owner) + STACK),
            );
            // SAFETY: this blocked receiver lent its buffer to SVC. The range
            // excludes the saved frame and expires before the task resumes.
            let bytes =
                unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
            if let Some(done) = receiver
                .drain_into(bytes, || {
                    (reg(Register::Flags) & 16 == 0).then(|| reg(UART) as u8)
                })
                .unwrap_or_else(|_| fatal())
            {
                let t = &w.threads[done];
                let n = t.io.done as u32;
                if done == id {
                    f.reply(n)
                } else {
                    // This is a distinct blocked thread's saved exception frame.
                    unsafe { (*(t.stack.sp() as *mut Frame)).reply(n) }
                }
            }
        }
        set(Register::Mask, if w.pending() { 16 } else { 0 });
        w.threads[w.current()].stack.sp()
    }
}

static mut STATE: MaybeUninit<State> = MaybeUninit::uninit();
pub(super) fn make_gateway() -> Gateway {
    let tops = stack_tops();
    let threads = core::array::from_fn(|id| {
        let top = tops[id];
        let build = Chain(
            |mut t: Thread| {
                t.stack.save(top);
                Ok::<_, ()>(t)
            },
            |mut t: Thread| {
                t.stack.save(frame(
                    t.stack.sp(),
                    if id == 0 {
                        idle as usize
                    } else {
                        translator as usize
                    },
                ));
                Ok(t)
            },
        );
        build
            .init(Task {
                stack: Dedicated::default(),
                properties: (),
                io: Receive::default(),
            })
            .unwrap()
    });
    Gateway(Workers::new(threads))
}
fn entries() -> [usize; 4] {
    if ROLE == MONITOR {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    } else {
        [idle as usize, open as usize, alert as usize, close as usize]
    }
}
pub(super) fn make_device() -> Device {
    require(stack_tops()[0] == bottom() + STACK);
    Device {
        scheduler: Schedule::new(),
        #[cfg(not(route_fixed))]
        handlers: Registry::new(entries()),
        ticks: 0,
        // In SVC test images let idle issue its self-test before the first dry report.
        level: if cfg!(route_test) && ROLE == MONITOR {
            40
        } else {
            ROLE as u32
        },
        gate: Gate::default(),
        buf: [0; 8],
        pos: 0,
    }
}
#[no_mangle]
extern "C" fn boot() -> usize {
    // Boot runs once in SVC. No equal-priority exception can enter concurrently.
    let (state, sp) = super::init();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) }
    #[cfg(feature = "ram-vectors")]
    vectors::install();
    configure();
    // The controller can reply immediately after seeing the stack address.
    // Changing PL011 FEN afterwards would flush the first received byte.
    if matches!(ROLE, MONITOR | ACTUATOR) {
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
    require(valid(sp, 64) && sp % 8 == 0);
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
                *next = super::sibling(state, *next)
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

#[cfg(feature = "alloc")]
pub(super) mod arena;
