//! Image composition and application routing. Hardware access lives in the port.
#![deny(unsafe_op_in_unsafe_fn)]
#[path = "../../platforms/bounds.rs"]
mod bounds;
#[path = "../../platforms/cortex_m3/mod.rs"]
mod cpu;
#[path = "../../boards/lm3s811/mod.rs"]
mod hardware;
#[path = "../../platforms/io.rs"]
mod io;
#[path = "../../platforms/irq.rs"]
mod irq;
use super::{Schedule, State, ROLE};
use core::{mem::MaybeUninit, ptr::addr_of_mut};
use cpu::user_region;
#[cfg(not(feature = "stack-exp"))]
use cpu::user_word;
pub(super) use cpu::{frame, idle, service};
use hardware::{console, DataPort};
use io::Serial;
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

#[repr(align(8))]
struct Space([u8; STRIDE * COUNT]);
#[link_section = ".stacks"]
static mut SPACE: MaybeUninit<Space> = MaybeUninit::uninit();
pub(super) fn bottom() -> usize {
    addr_of_mut!(SPACE) as usize + HEADER
}
fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
pub(super) fn emit(bytes: &[u8]) -> bool {
    call(4, bytes.as_ptr() as usize, bytes.len()) == bytes.len() as u32
}
extern "C" fn exit() -> ! {
    call(2, 0, 0);
    halt()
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
    fatal()
}
// The serial panic handler never formats PanicInfo. Keep checks in release
// builds without embedding each predicate and its source location.
#[cold]
#[inline(never)]
fn fatal() -> ! {
    console(b"PANIC");
    halt()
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
        let Some(entry) = self.handlers.lookup(id) else {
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
                console(b"FULL");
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
                // Compare before increment so the common path need not
                // narrow the sum to u16 before testing the period.
                if self.ticks == 5000 - 1 {
                    self.ticks = 0;
                    return self.post(Id(1), sp);
                }
                self.ticks += 1;
            }
            Request::Receive => {
                while let Some(byte) = DataPort.read() {
                    self.buf[self.pos] = byte;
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
                let Some(id) = Id::service(a) else {
                    f.reply(u32::MAX);
                    return sp;
                };
                let Some(entry) = self.handlers.lookup(id) else {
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

fn require(ok: bool) {
    if !ok {
        fatal()
    }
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
        DataPort.write(unsafe { core::slice::from_raw_parts(ptr as *const u8, len) });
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
        kvprintf(fmt, &mut args, |byte| console(&[byte]))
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
            if !DataPort.ready() {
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
                .drain_into(bytes, || DataPort.read())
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
        DataPort.rx_irq(w.pending());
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
    require(stack_tops()[0] == bottom() + STACK);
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
    hardware::vectors::install();
    hardware::configure(ROLE == MONITOR && !cfg!(feature = "stack-exp"));
    // The controller can reply immediately after seeing the stack address.
    // Changing PL011 FEN afterwards would flush the first received byte.
    if matches!(ROLE, MONITOR | ACTUATOR) {
        DataPort.write(&message(ROLE as u16, bottom() as u32));
    } else if ROLE == GATEWAY && cfg!(feature = "stack-exp") {
        for id in 0..COUNT {
            DataPort.write(&message(2, base(id) as u32));
        }
    }
    sp
}
fn dispatch(sp: usize, exception: u32, f: &mut Frame) -> usize {
    // SAFETY: boot initialized STATE and equal-priority handlers serialize access.
    let state = unsafe { (*addr_of_mut!(STATE)).assume_init_mut() };
    use irq::Cause;
    let r = match irq::decode::<{ cpu::SVC }, { hardware::TIMER }, { hardware::UART_VECTOR }>(
        exception,
    ) {
        Cause::Service if f.args[0] <= 255 => Request::Service(f.args[0] as u8),
        Cause::Tick => Request::Tick,
        Cause::Receive => Request::Receive,
        _ => Request::Unknown,
    };
    if let Request::Service(code) = r {
        let n = match code {
            2 | 6 | 7 | 9 | 10 => 0,
            1 | 11 | 12 => 1,
            8 => 3,
            _ => 2,
        };
        if !cpu::arguments(sp, f, n) {
            return sp;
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

#[cfg(feature = "alloc")]
#[path = "../../platforms/arena.rs"]
pub(super) mod arena;
