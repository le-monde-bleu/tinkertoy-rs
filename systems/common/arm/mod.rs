//! Image composition and application routing. Hardware access lives in the port.
#![deny(unsafe_op_in_unsafe_fn)]
#[path = "../../../platforms/bounds.rs"]
mod bounds;
#[path = "../../../platforms/cortex_m3/mod.rs"]
mod cpu;
#[path = "../../../boards/lm3s811/mod.rs"]
mod hardware;
#[path = "../../../platforms/io.rs"]
mod io;
#[path = "../../../platforms/irq.rs"]
mod irq;
use super::State;
use crate::COUNT;
#[cfg(event_image)]
use crate::{Control, Dispatch, ROLE};
use core::{mem::MaybeUninit, ptr::addr_of_mut};
use cpu::user_region;
#[cfg(not(feature = "stack-exp"))]
use cpu::user_word;
pub(super) use cpu::{frame, idle, service};
use hardware::{console, DataPort};
use io::Serial;
#[cfg(event_image)]
use tt_execution::composition::{Controller, Dispatcher};
#[cfg(not(lifecycle))]
use tt_execution::runtime::*;
use tt_memory::heap::HEADER;
#[cfg(any(event_image, all(gateway, feature = "stack-exp")))]
use tt_services::wire::*;
use tt_task::task::*;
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
    reserve_stacks::<crate::StackHeap>(arena)
}
fn reserve_stacks<'a, P: tt_memory::heap::StackPool<'a, STACK>>(
    arena: &'a mut [u8],
) -> [usize; COUNT] {
    let mut heap = P::open(arena).unwrap();
    core::array::from_fn(|id| {
        let region = heap.reserve().unwrap();
        let offset = P::offset(&region);
        // The port requires disjoint stack frames in task-index order.
        require(offset == id * STRIDE + HEADER);
        addr_of_mut!(SPACE) as usize + offset + STACK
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
// Cortex-M returns via the exit trampoline in LR.
#[cfg(event_image)]
fn finish_event() {}
#[cfg(not(lifecycle))]
use emit as send_packet;
#[cfg(gateway)]
fn receive_packet(frame: &mut [u8; 32]) -> bool {
    call(3, frame.as_mut_ptr() as usize, frame.len()) == 32
}
// A standalone event image supplies its own safe service bindings.
#[cfg(all(event_image, not(any(monitor, actuator))))]
mod events {
    #![forbid(unsafe_code)]
    include!(concat!(env!("CARGO_MANIFEST_DIR"), "/bindings.rs"));
}
#[cfg(monitor)]
#[path = "../../../bindings/monitor.rs"]
mod events;
#[cfg(actuator)]
#[path = "../../../bindings/actuator.rs"]
mod events;
#[cfg(event_image)]
use events::*;
#[cfg(gateway)]
#[path = "../../../bindings/gateway.rs"]
mod gateway_app;
#[cfg(gateway)]
use gateway_app::translator;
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

pub(super) fn require(ok: bool) {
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
    use tt_services::print::{kvprintf, Arguments};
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
#[cfg(event_image)]
#[path = "events.rs"]
mod controller;
#[cfg(event_image)]
pub(super) use controller::{make_device, Device};
#[cfg(gateway)]
#[path = "../../gateway/workers.rs"]
mod workers;
#[cfg(gateway)]
pub(super) use workers::{make_gateway, Gateway};
static mut STATE: MaybeUninit<State> = MaybeUninit::uninit();
#[no_mangle]
extern "C" fn boot() -> usize {
    // Boot runs once in SVC. No equal-priority exception can enter concurrently.
    let (state, sp) = super::init();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) }
    #[cfg(feature = "ram-vectors")]
    hardware::vectors::install();
    hardware::configure(cfg!(monitor) && !cfg!(feature = "stack-exp"));
    // The controller can reply immediately after seeing the stack address.
    // Changing PL011 FEN afterwards would flush the first received byte.
    #[cfg(event_image)]
    {
        DataPort.write(&message(ROLE as u16, bottom() as u32));
    }
    #[cfg(all(gateway, feature = "stack-exp"))]
    {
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
#[path = "../../../platforms/arena.rs"]
pub(super) mod arena;
