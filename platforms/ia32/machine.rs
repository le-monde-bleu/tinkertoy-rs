//! Trusted i386 application port. The standalone kernel.rs tests Multiboot and C ABI.
use super::app;
#[path = "pc.rs"]
mod pc;
use core::{
    arch::{asm, global_asm},
    mem::{size_of, MaybeUninit},
    ptr::addr_of_mut,
};
#[cfg(not(lifecycle))]
use pc::input;
#[allow(unused_imports)]
#[cfg(dynamic)]
pub(super) use pc::interrupts_enabled;
#[cfg(not(edge))]
pub(super) use pc::wait_for_irq;
use pc::{configure, out};
pub(super) use pc::{fatal, stop, write};

use tinkertoy_rs::task::X86Frame;

global_asm!(
    ".set APP,1",
    ".set TT_IRQ,1",
    include_str!("../../src/foundation/boot.s"),
    options(raw)
);

pub(super) const SIZE: usize = 4096;
pub(super) const COUNT: usize = if cfg!(any(gateway, lifecycle)) { 4 } else { 1 };
#[repr(align(16))]
struct Stacks {
    _bytes: [[u8; SIZE]; COUNT],
}
static mut STACKS: MaybeUninit<Stacks> = MaybeUninit::uninit();
use tinkertoy_rs::port::irq::Gate;
#[cfg(gateway)]
use tinkertoy_rs::port::irq::Packet;
static DISPATCH: Gate = Gate::new();
static mut STATE: MaybeUninit<app::State> = MaybeUninit::uninit();
pub(super) fn require(ok: bool) {
    if !ok {
        fatal()
    }
}
pub(super) fn top(id: usize) -> usize {
    require(id < COUNT);
    addr_of_mut!(STACKS) as usize + (id + 1) * SIZE
}
pub(super) fn frame(limit: usize, entry: usize) -> usize {
    // i386 SysV expects ESP+4 aligned to 16 on function entry. Tasks never return.
    let sp = (limit & !15)
        .checked_sub(4 + size_of::<X86Frame>())
        .unwrap();
    let base = top(0) - SIZE;
    require(sp >= base && limit <= top(COUNT - 1));
    require((sp - base) / SIZE == (limit - 1 - base) / SIZE);
    let initial = X86Frame {
        eip: entry as u32,
        cs: 8,
        eflags: 0x202,
        ..Default::default()
    };
    // SAFETY: aligned, in one inactive stack, checked above.
    unsafe { (sp as *mut X86Frame).write(initial) }
    sp
}
pub(super) fn ready() {
    // Signal first idle entry to the host on COM2 without adding protocol bytes to COM1.
    out(0x2f8, b'R');
}
#[cfg(not(edge))]
pub(super) extern "C" fn idle() -> ! {
    ready();
    loop {
        wait_for_irq()
    }
}
pub(super) fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
pub(super) fn service(mut id: u32, words: [usize; 3]) -> u32 {
    unsafe { asm!("int 255",inout("eax") id,in("edx") words.as_ptr()) }
    id
}
pub(super) fn emit(bytes: &[u8]) {
    let sent = call(4, bytes.as_ptr() as usize, bytes.len());
    require(sent == bytes.len() as u32);
}
pub(super) struct Request {
    pub(super) code: u32,
    pub(super) a: usize,
    pub(super) b: usize,
    #[cfg(lifecycle)]
    pub(super) c: usize,
}
impl Request {
    fn read(sp: usize, id: usize) -> Self {
        let f = unsafe { &*(sp as *const X86Frame) };
        let ptr = f.edx as usize;
        require(ptr % 4 == 0 && region(sp, id, ptr, 12));
        let [a, b, _c] = unsafe { (ptr as *const [usize; 3]).read() };
        Self {
            code: f.eax,
            a,
            b,
            #[cfg(lifecycle)]
            c: _c,
        }
    }
}

type Window = tinkertoy_rs::port::Stack<SIZE, { size_of::<X86Frame>() }, 4>;
#[inline(always)]
fn window(id: usize) -> Window {
    Window::new(top(id) - SIZE)
}
pub(super) fn region(sp: usize, id: usize, p: usize, n: usize) -> bool {
    window(id).payload(sp, p, n)
}
#[cfg(not(lifecycle))]
pub(super) fn rx_ready() -> bool {
    input(0x3fd) & 1 != 0
}
#[cfg(not(lifecycle))]
pub(super) fn read_byte() -> Option<u8> {
    rx_ready().then(|| input(0x3f8))
}
#[cfg(gateway)]
pub(super) fn arm_rx(pending: bool) {
    out(0x3f9, pending as u8)
}
#[cfg(gateway)]
pub(super) fn receive_bytes(workers: &mut tinkertoy_rs::runtime::Workers) -> Option<usize> {
    let receiver = workers.receiver()?;
    let (id, sp, addr, len) = receiver.destination();
    require(region(sp, id, addr, len));
    let packet = Packet::<8>::poll(receiver.remaining(), read_byte);
    let mut staged = packet.bytes().iter().copied();
    // SAFETY: exact payload of the blocked owner. Only a local iterator
    // runs during this borrow, and the dispatcher excludes reentry.
    let bytes = unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
    receiver
        .drain_into(bytes, || staged.next())
        .unwrap_or_else(|_| fatal())
}
pub(super) fn reply(sp: usize, n: u32) {
    let id = sp.wrapping_sub(top(0) - SIZE) / SIZE;
    require(window(id).frame(sp));
    // SAFETY: called only for a suspended task's saved frame.
    unsafe { (*(sp as *mut X86Frame)).eax = n }
}
#[no_mangle]
unsafe extern "C" fn setup() -> usize {
    let init = DISPATCH.initialize().unwrap_or_else(|| fatal());
    // SAFETY: single initialization with interrupts disabled before LIDT.
    unsafe { configure() };
    let (state, sp) = start();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) };
    init.publish();
    sp
}
fn start() -> (app::State, usize) {
    if cfg!(lifecycle) {
        out(0x21, if cfg!(dynamic) { 0xfe } else { 0xff })
    } else if !cfg!(any(monitor, sampler)) {
        out(0x21, 0xef)
    }
    app::State::new()
}
#[no_mangle]
unsafe extern "C" fn route(sp: usize, vector: u32) -> usize {
    // Interrupt gates serialize the single CPU. Never borrow a frame while replacing it.
    let Some(cause) = tinkertoy_rs::port::Trap::ia32(vector) else {
        write(b"FAULT");
        out(0x3f8, vector as u8);
        stop()
    };
    let entry = DISPATCH.enter().unwrap_or_else(|| fatal());
    // SAFETY: initialized by setup and serialized by interrupt gates.
    let state = unsafe { (*addr_of_mut!(STATE)).assume_init_mut() };
    let next = dispatch(state, sp, cause);
    require(window(owner(state)).frame(next));
    entry.finish();
    next
}
fn owner(state: &app::State) -> usize {
    #[cfg(lifecycle)]
    {
        state.physical()
    }
    #[cfg(not(lifecycle))]
    {
        state.current()
    }
}
fn dispatch(state: &mut app::State, sp: usize, cause: tinkertoy_rs::port::Trap) -> usize {
    use tinkertoy_rs::port::Trap;
    let id = owner(state);
    require(window(id).frame(sp));
    if cause == Trap::Service {
        let r = Request::read(sp, id);
        if r.code == 4 {
            require(region(sp, id, r.a, r.b));
            // SAFETY: validated output region above the suspended frame.
            write(unsafe { core::slice::from_raw_parts(r.a as *const u8, r.b) });
            reply(sp, r.b as u32);
            return sp;
        }
        return state.service(sp, r);
    }
    let next = if cause == Trap::Receive {
        state.receive(sp)
    } else {
        state.tick(sp)
    };
    out(0x20, 32);
    next
}
