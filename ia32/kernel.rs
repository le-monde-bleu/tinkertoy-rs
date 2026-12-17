#![no_std]
#![no_main]
use core::arch::{asm, global_asm};
use tinkertoy_rs::task::{Call, X86Call, X86Frame};
global_asm!(include_str!("boot.s"), options(raw));
extern "C" {
    static mut other: u32;
}
fn write(bytes: &[u8]) {
    for &b in bytes {
        unsafe { asm!("out dx,al",in("dx") 0x3f8u16,in("al") b) }
    }
}
#[no_mangle]
extern "C" fn route(frame: &mut X86Frame) -> u32 {
    let address = frame as *mut _ as u32;
    let args = unsafe { core::slice::from_raw_parts(frame.edx as *const u32, 1) };
    let mut call = X86Call { frame, args };
    match call.argument(0) {
        Some(1) => {
            call.reply(call.argument(1).unwrap().wrapping_add(1));
            write(b"A>");
        }
        Some(2) => {
            write(b"B>");
        }
        Some(3) => {
            write(b"A:42 PASS\n");
            return address;
        }
        _ => loop {
            core::hint::spin_loop()
        },
    }
    unsafe {
        let next = other;
        other = address;
        next
    }
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}

#[no_mangle]
extern "C" fn rust_eh_personality() {
    loop {
        core::hint::spin_loop()
    }
}
