//! Independent multiboot images. Only one role is linked into each ELF.
#![no_std]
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
fn top(id: usize) -> usize {
    assert!(id < COUNT);
    addr_of_mut!(STACKS) as usize + (id + 1) * SIZE
}
fn frame(limit: usize, entry: usize) -> usize {
    // i386 SysV expects ESP+4 aligned to 16 on function entry. Tasks never return.
    let sp = (limit & !15) - 4 - size_of::<X86Frame>();
    assert!(sp >= top(0) - SIZE);
    unsafe {
        (sp as *mut X86Frame).write(X86Frame {
            eip: entry as u32,
            cs: 8,
            eflags: 0x202,
            ..Default::default()
        })
    }
    sp
}
extern "C" fn idle() -> ! {
    // Signal first idle entry to the host on COM2 without adding protocol bytes to COM1.
    out(0x2f8, b'R');
    loop {
        unsafe { asm!("hlt") }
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
    assert_eq!(
        call(4, bytes.as_ptr() as usize, bytes.len()),
        bytes.len() as u32
    )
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
        assert!(ptr % 4 == 0 && region(sp, id, ptr, 12));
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
    p >= sp + size_of::<X86Frame>() && p.checked_add(n).is_some_and(|end| end <= top(id))
}
fn reply(sp: usize, n: u32) {
    unsafe { (*(sp as *mut X86Frame)).eax = n }
}
#[no_mangle]
unsafe extern "C" fn setup() -> usize {
    configure();
    if cfg!(lifecycle) {
        out(0x21, if cfg!(dynamic) { 0xfe } else { 0xff })
    } else if !cfg!(monitor) {
        out(0x21, 0xef)
    }
    let (state, sp) = app::State::new();
    addr_of_mut!(STATE).write(MaybeUninit::new(state));
    sp
}
#[no_mangle]
unsafe extern "C" fn route(sp: usize, vector: u32) -> usize {
    // Interrupt gates serialize the single CPU. Never borrow a frame while replacing it.
    if !matches!(vector, 32 | 36 | 255) {
        write(b"FAULT");
        out(0x3f8, vector as u8);
        stop()
    }
    let state = (*addr_of_mut!(STATE)).assume_init_mut();
    let id = state.current();
    assert!(sp >= top(id) - SIZE && sp + size_of::<X86Frame>() <= top(id));
    if vector == 255 {
        let r = Request::read(sp, id);
        if r.code == 4 {
            assert!(region(sp, id, r.a, r.b));
            write(core::slice::from_raw_parts(r.a as *const u8, r.b));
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
