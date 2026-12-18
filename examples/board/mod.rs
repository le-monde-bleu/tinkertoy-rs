//! Only this board adapter touches raw registers, stacks and memory.
use super::{Schedule, State, ROLE};
use core::{
    arch::{asm, global_asm},
    mem::MaybeUninit,
    ptr::{addr_of_mut, read_volatile, write_volatile},
};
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
const COUNT: usize = if matches!(ROLE, GATEWAY | 3) { 4 } else { 1 };
const UART: usize = 0x4000_d000;
const CONSOLE: usize = 0x4000_c000;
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
        let region = heap.allocate(STACK).unwrap();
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
fn reg(address: usize) -> u32 {
    unsafe { read_volatile(address as *const u32) }
}
fn set(address: usize, v: u32) {
    unsafe { write_volatile(address as *mut u32, v) }
}
fn send(port: usize, data: &[u8]) {
    for b in data {
        while reg(port + 0x18) & 32 != 0 {}
        set(port, *b as u32)
    }
}
fn configure() {
    // UART1 receive interrupt, exception 22. Keep SVC, SysTick and UART at equal priority.
    set(UART + 0x30, 0);
    set(UART + 0x2c, 0x70);
    set(UART + 0x44, 0x7ff);
    set(UART + 0x38, 16);
    set(UART + 0x30, 0x301);
    set(0xe000_e100, 1 << 6);
    if ROLE == MONITOR && !cfg!(feature = "stack-exp") {
        set(0xe000_e014, 24999);
        set(0xe000_e018, 0);
        set(0xe000_e010, 7);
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
    send(CONSOLE, b"PANIC");
    halt()
}

pub(super) fn frame(top: usize, entry: usize) -> usize {
    let ptr = top - core::mem::size_of::<Frame>();
    assert!(ptr >= bottom() && top <= base(COUNT - 1) + STACK && top % 8 == 0);
    // top is either a fresh stack or the base of the interrupted task's saved frame.
    // The size-optimized ARM build used 96 B of scratch space for Frame::entry.
    // All fields are u32 words. Zero the entire frame before setting PC/LR/xPSR.
    let dst = ptr as *mut Frame;
    unsafe {
        dst.write_bytes(0, 1);
        (*dst).pc = entry as u32 & !1;
        (*dst).lr = exit as usize as u32 | 1;
        (*dst).xpsr = 1 << 24;
    }
    ptr
}

pub(super) struct Device {
    scheduler: Schedule,
    handlers: Registry<4>,
    ticks: u16,
    level: u32,
    gate: Gate,
    buf: [u8; 8],
    pos: usize,
}
impl Device {
    pub(super) fn start(&self, id: Id, top: usize) -> usize {
        frame(top, self.handlers.lookup(id).unwrap())
    }
    pub(super) fn post(&mut self, id: Id, sp: usize) -> usize {
        if self.handlers.lookup(id).is_none() {
            return sp;
        }
        match self.scheduler.post(id, sp) {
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
        match r {
            Request::Tick if ROLE == MONITOR => {
                self.ticks += 1;
                if self.ticks == 5000 {
                    self.ticks = 0;
                    return self.post(Id(1), sp);
                }
            }
            Request::Receive => {
                while reg(UART + 0x18) & 16 == 0 {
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
            Request::Service(12) => {
                let ok = a < 4
                    && self
                        .handlers
                        .unregister(Id(a as u8), |id| self.scheduler.busy(id))
                        .is_ok();
                f.reply(if ok { 0 } else { u32::MAX });
            }
            Request::Service(1) => {
                if !(1..=3).contains(&a) || self.handlers.lookup(Id(a as u8)).is_none() {
                    f.reply(u32::MAX);
                    return sp;
                }
                f.reply(0);
                return self.post(Id(a as u8), sp);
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
            if self.next % 4 != 0 || !user_region(self.sp, self.next, 4) {
                return None;
            }
            let v = reg(self.next);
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
        if cursor % 4 != 0 || !user_region(sp, cursor, 4) {
            return None;
        }
        let memory = List {
            sp,
            next: reg(cursor) as usize,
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
        assert!(sp >= base(id) && sp + 64 <= base(id) + STACK);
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
        while w.pending() && reg(UART + 0x18) & 16 == 0 {
            let byte = reg(UART) as u8;
            if let Some(done) = w.byte(byte, |addr, val| unsafe { (addr as *mut u8).write(val) }) {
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
        set(UART + 0x38, if w.pending() { 16 } else { 0 });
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
pub(super) fn make_device() -> Device {
    assert_eq!(stack_tops()[0], bottom() + STACK);
    let entries = if ROLE == MONITOR {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    } else {
        [idle as usize, open as usize, alert as usize, close as usize]
    };
    Device {
        scheduler: Schedule::new(),
        handlers: Registry::new(entries),
        ticks: 0,
        level: ROLE as u32,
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
    assert!(valid(sp, 64) && sp % 8 == 0);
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
            if !user_region(sp, cursor, 4) || cursor % 4 != 0 {
                f.reply(u32::MAX);
                return sp;
            }
            let words = reg(cursor) as usize;
            if !user_region(sp, words, 4 * n) || words % 4 != 0 {
                f.reply(u32::MAX);
                return sp;
            }
            for i in 0..n {
                f.args[1 + i] = reg(words + 4 * i)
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
    const VTOR: usize = 0xe000_ed08;
    #[repr(align(256))]
    struct Table([u32; 64]);
    static mut RAM: Table = Table([0; 64]);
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
        unsafe {
            addr_of_mut!(RAM.0)
                .cast::<u32>()
                .add(n)
                .write_volatile(handler.unwrap_or(fault) as usize as u32)
        }
        barrier();
        true
    }
    pub(super) fn install() {
        let table = addr_of_mut!(RAM).cast::<u32>();
        // Address zero is a valid flash address on this board. Read via LDR.
        for i in 0..64 {
            let word: u32;
            if i < 23 {
                unsafe { asm!("ldr {}, [{}]",out(reg) word,in(reg) i*4,options(readonly,nostack)) }
            } else {
                word = fault as usize as u32
            }
            unsafe { table.add(i).write_volatile(word) }
        }
        barrier();
        set(VTOR, table as u32);
        barrier();
        assert_eq!(reg(VTOR), table as u32);
        assert!(register(11, None));
        assert_eq!(reg(table as usize + 44), fault as usize as u32);
        assert!(register(11, Some(switch)));
    }
}

#[cfg(feature = "alloc")]
pub(super) mod arena;
