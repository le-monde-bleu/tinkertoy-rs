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
#[path = "../platforms/arena.rs"]
mod arena;
#[path = "../platforms/ia32/mod.rs"]
mod cpu;
#[path = "../platforms/io.rs"]
#[allow(dead_code)]
mod io;
#[path = "../platforms/irq.rs"]
mod irq;
use irq::Cause;
#[path = "../boards/pc/mod.rs"]
#[allow(dead_code)]
mod pc;
use cpu::stop;
use io::Serial;
#[path = "../platforms/bounds.rs"]
mod bounds;
#[path = "../platforms/ia32/context.rs"]
mod context;
use context::*;
#[cfg(dynamic)]
use cpu::interrupts_enabled;
use cpu::wait_for_irq;
#[cfg(dynamic)]
mod policies;

use core::{arch::global_asm, mem::MaybeUninit, ptr::addr_of_mut};
use pc::*;
#[cfg(any(monitor, actuator))]
use tinkertoy_rs::wire::*;
global_asm!(
    include_str!("../platforms/ia32/boot.s"),
    include_str!("../platforms/ia32/restore.s"),
    include_str!("../platforms/ia32/traps.s"),
    options(raw)
);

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
extern "C" fn idle() -> ! {
    // Signal first idle entry to the host on COM2 without adding protocol bytes to COM1.
    signal_ready();
    loop {
        wait_for_irq()
    }
}
fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
fn emit(bytes: &[u8]) {
    let sent = call(4, bytes.as_ptr() as usize, bytes.len());
    require(sent == bytes.len() as u32);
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
        .drain_into(bytes, || Com.read())
        .unwrap_or_else(|_| fatal())
}
#[no_mangle]
unsafe extern "C" fn setup() -> usize {
    // SAFETY: single initialization with interrupts disabled before LIDT.
    unsafe { cpu::configure() };
    pc::configure();
    let (state, sp) = start();
    unsafe { addr_of_mut!(STATE).write(MaybeUninit::new(state)) };
    sp
}
fn start() -> (app::State, usize) {
    if cfg!(lifecycle) {
        mask(cfg!(dynamic), false)
    } else if !cfg!(monitor) {
        mask(false, true)
    }
    app::State::new()
}
fn fault(vector: u32) -> ! {
    write(b"FAULT");
    Com.write(&[vector as u8]);
    stop()
}
#[inline(always)]
fn interrupt(sp: usize, vector: u32) -> usize {
    let cause = irq::decode::<{ cpu::SVC }, { pc::TIMER }, { pc::UART_VECTOR }>(vector);
    if cause == Cause::Fault {
        fault(vector)
    }
    // SAFETY: initialized by setup and serialized by interrupt gates.
    dispatch(
        unsafe { (*addr_of_mut!(STATE)).assume_init_mut() },
        sp,
        cause,
    )
}
fn dispatch(state: &mut app::State, sp: usize, cause: Cause) -> usize {
    let id = state.current();
    require(frame_fits(sp, id));
    if cause == Cause::Service {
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
    let next = if cause == Cause::Receive {
        state.receive(sp)
    } else {
        state.tick(sp)
    };
    ack();
    next
}
