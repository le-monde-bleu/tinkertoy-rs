//! Independent multiboot images. Only one role is linked into each ELF.
#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
#![no_main]
#[cfg(lifecycle)]
#[path = "app_lifecycle.rs"]
mod app;
#[cfg(gateway)]
#[path = "app_gateway.rs"]
mod app;
#[cfg(any(monitor, actuator))]
#[path = "app_events.rs"]
mod app;
#[cfg(dynamic)]
#[path = "../examples/board/arena.rs"]
mod arena;
mod pc;
#[cfg(dynamic)]
mod policies;

use core::{
    arch::{asm, global_asm},
    mem::{size_of, MaybeUninit},
    ptr::addr_of_mut,
};
use pc::*;
use tinkertoy_rs::task::X86Frame;
#[cfg(not(lifecycle))]
use tinkertoy_rs::wire::*;
global_asm!(".set APP,1", include_str!("boot.s"), options(raw));

const SIZE: usize = 4096;
const COUNT: usize = if cfg!(any(gateway, lifecycle)) { 4 } else { 1 };
#[repr(align(16))]
struct Stacks {
    _bytes: [[u8; SIZE]; COUNT],
}
static mut STACKS: MaybeUninit<Stacks> = MaybeUninit::uninit();
static mut STATE: MaybeUninit<app::State> = MaybeUninit::uninit();
fn require(ok: bool) {
    if !ok {
        fatal()
    }
}
fn top(id: usize) -> usize {
    require(id < COUNT);
    addr_of_mut!(STACKS) as usize + (id + 1) * SIZE
}
fn frame(limit: usize, entry: usize) -> usize {
    // i386 SysV expects ESP+4 aligned to 16 on function entry. Tasks never return.
    let sp = (limit & !15) - 4 - size_of::<X86Frame>();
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
extern "C" fn idle() -> ! {
    // Signal first idle entry to the host on COM2 without adding protocol bytes to COM1.
    out(0x2f8, b'R');
    loop {
        wait_for_irq()
    }
}
fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
fn service(mut id: u32, words: [usize; 3]) -> u32 {
    unsafe { asm!("int 255",inout("eax") id,in("edx") words.as_ptr()) }
    id
}
fn emit(bytes: &[u8]) {
    let sent = call(4, bytes.as_ptr() as usize, bytes.len());
    require(sent == bytes.len() as u32);
}
struct Request {
    code: u32,
    a: usize,
    b: usize,
    #[cfg(lifecycle)]
    c: usize,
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
fn region(sp: usize, id: usize, p: usize, n: usize) -> bool {
    sp <= top(id) - size_of::<X86Frame>()
        && p >= sp + size_of::<X86Frame>()
        && p.checked_add(n).is_some_and(|end| end <= top(id))
}
#[cfg(gateway)]
fn receive_bytes(workers: &mut tinkertoy_rs::runtime::Workers) -> Option<usize> {
    let receiver = workers.receiver()?;
    let (id, sp, addr, len) = receiver.destination();
    require(sp >= top(id) - SIZE && region(sp, id, addr, len));
    // SAFETY: the blocked task lent this buffer to the receive syscall.
    // Its stack cannot resume during this interrupt, and no frame overlaps it.
    let bytes = unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
    receiver
        .drain_into(bytes, || (input(0x3fd) & 1 != 0).then(|| input(0x3f8)))
        .unwrap_or_else(|_| fatal())
}
fn reply(sp: usize, n: u32) {
    require(sp % 4 == 0 && sp >= top(0) - SIZE && sp <= top(COUNT - 1) - size_of::<X86Frame>());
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
    if cfg!(lifecycle) {
        out(0x21, if cfg!(dynamic) { 0xfe } else { 0xff })
    } else if !cfg!(monitor) {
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
    require(sp % 4 == 0 && (top(id) - SIZE..=top(id) - size_of::<X86Frame>()).contains(&sp));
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
