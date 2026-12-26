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

global_asm!(".set APP,1", include_str!("boot.s"), options(raw));

pub(super) const SIZE: usize = 4096;
#[cfg(tt_open)]
pub(super) const COUNT: usize = super::app::COUNT;
#[cfg(not(tt_open))]
pub(super) const COUNT: usize = if cfg!(any(gateway, lifecycle)) { 4 } else { 1 };
#[repr(align(16))]
struct Stacks {
    #[cfg(tt_open)]
    _bytes: [u8; super::BYTES],
    #[cfg(not(tt_open))]
    _bytes: [[u8; SIZE]; COUNT],
}
static mut STACKS: MaybeUninit<Stacks> = MaybeUninit::uninit();
static mut STATE: MaybeUninit<app::State> = MaybeUninit::uninit();
pub(super) fn require(ok: bool) {
    if !ok {
        fatal()
    }
}
pub(super) fn top(id: usize) -> usize {
    require(id < COUNT);
    #[cfg(tt_open)]
    return addr_of_mut!(STACKS) as usize + super::ENDS[id];
    #[cfg(not(tt_open))]
    { addr_of_mut!(STACKS) as usize + (id + 1) * SIZE }
}
pub(super) fn frame(limit: usize, entry: usize) -> usize {
    // i386 SysV expects ESP+4 aligned to 16 on function entry. Tasks never return.
    let sp = (limit & !15)
        .checked_sub(4 + size_of::<X86Frame>())
        .unwrap();
    #[cfg(tt_open)]
    {
        let id = super::slot(sp.wrapping_sub(addr_of_mut!(STACKS) as usize));
        require(valid(id, sp) && limit == top(id));
    }
    #[cfg(not(tt_open))]
    {
        let base = top(0) - SIZE;
        require(sp >= base && limit <= top(COUNT - 1));
        require((sp - base) / SIZE == (limit - 1 - base) / SIZE);
    }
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

#[cfg(tt_open)]
pub(super) fn valid(id: usize, sp: usize) -> bool { window(id).frame(sp) }
#[cfg(tt_open)]
type Window = tt_startup::Window<{size_of::<X86Frame>()},4>;
#[cfg(not(tt_open))]
type Window = tinkertoy_rs::port::Stack<SIZE, { size_of::<X86Frame>() }, 4>;
#[inline(always)]
fn window(id: usize) -> Window {
    #[cfg(tt_open)]
    return super::window(addr_of_mut!(STACKS) as usize, id);
    #[cfg(not(tt_open))]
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
    // SAFETY: the blocked task lent this buffer to the receive syscall.
    // Its stack cannot resume during this interrupt, and no frame overlaps it.
    let bytes = unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
    receiver
        .drain_into(bytes, read_byte)
        .unwrap_or_else(|_| fatal())
}
pub(super) fn reply(sp: usize, n: u32) {
    #[cfg(tt_open)]
    let id = super::slot(sp.wrapping_sub(addr_of_mut!(STACKS) as usize));
    #[cfg(not(tt_open))]
    let id = sp.wrapping_sub(top(0) - SIZE) / SIZE;
    require(window(id).frame(sp));
    // SAFETY: called only for a suspended task's saved frame.
    unsafe { (*(sp as *mut X86Frame)).eax = n }
}
#[no_mangle]
unsafe extern "C" fn setup() -> usize {
    // SAFETY: single initialization with interrupts disabled before LIDT.
    unsafe { configure() };
    let (state, sp) = start();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) };
    sp
}
fn start() -> (app::State, usize) {
    #[cfg(tt_open)]
    out(0x21, 0xff ^ (app::TIMER as u8) ^ ((app::RX as u8) << 4));
    #[cfg(not(tt_open))]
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
    if !matches!(vector, 32 | 36 | 255) {
        write(b"FAULT");
        out(0x3f8, vector as u8);
        stop()
    }
    // SAFETY: initialized by setup and serialized by interrupt gates.
    dispatch(
        unsafe { (*addr_of_mut!(STATE)).assume_init_mut() },
        sp,
        vector,
    )
}
fn dispatch(state: &mut app::State, sp: usize, vector: u32) -> usize {
    let id = state.current();
    require(window(id).frame(sp));
    if vector == 255 {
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
    let next = if vector == 36 {
        state.receive(sp)
    } else {
        state.tick(sp)
    };
    out(0x20, 32);
    next
}
