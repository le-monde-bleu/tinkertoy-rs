//! Cortex-M3 exception ABI. Stack storage is supplied by the image.
include!("mask.rs");
use super::{base, bottom, bounds, exit, require, COUNT, STACK, STRIDE};
use core::{
    arch::{asm, global_asm},
    ptr::read_volatile,
};
use tinkertoy_rs::task::*;
global_asm!(include_str!("switch.s"), options(raw));
pub(crate) fn service(id: u32, words: [usize; 3]) -> u32 {
    // AAPCS32 integer va_list: r1 points to the cursor, not the first argument.
    let cursor = words.as_ptr();
    let ret: u32;
    unsafe { asm!("svc 0",inout("r0") id=>ret,in("r1") &cursor,clobber_abi("C")) }
    ret
}
#[export_name = "tt_idle"]
pub(crate) extern "C" fn idle() -> ! {
    loop {
        unsafe { asm!("wfi") }
    }
}
pub(crate) fn frame(top: usize, entry: usize) -> usize {
    let ptr = top.checked_sub(core::mem::size_of::<Frame>()).unwrap();
    require(frame_fits(ptr));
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

#[inline(always)]
pub(super) fn frame_fits(sp: usize) -> bool {
    if sp < bottom() {
        return false;
    }
    let slot = if COUNT == 1 {
        0
    } else {
        (sp - bottom()) / STRIDE
    };
    slot < COUNT && bounds::fits(sp, base(slot), STACK, core::mem::size_of::<Frame>(), 8)
}
pub(super) fn user_word(sp: usize, ptr: usize) -> Option<u32> {
    if ptr % 4 != 0 || !user_region(sp, ptr, 4) {
        return None;
    }
    // SAFETY: aligned word above the current exception frame, within this task.
    Some(unsafe { read_volatile(ptr as *const u32) })
}
fn valid(addr: usize, n: usize) -> bool {
    addr >= bottom()
        && addr
            .checked_add(n)
            .is_some_and(|end| end <= base(COUNT - 1) + STACK)
}
pub(super) fn user_region(sp: usize, ptr: usize, len: usize) -> bool {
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

pub(super) fn arguments(sp: usize, f: &mut Frame, n: usize) -> bool {
    if n > 0 {
        let cursor = f.args[1] as usize;
        let Some(words) = user_word(sp, cursor) else {
            f.reply(u32::MAX);
            return false;
        };
        let words = words as usize;
        if !user_region(sp, words, 4 * n) || words % 4 != 0 {
            f.reply(u32::MAX);
            return false;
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

    true
}

// The switch stub passes a PSP with the hardware and software frames stacked.
#[no_mangle]
extern "C" fn handle(sp: usize, exception: u32) -> usize {
    require(frame_fits(sp));
    // SAFETY: aligned frame in one slot, exclusively suspended by the single CPU.
    let frame = unsafe { &mut *(sp as *mut Frame) };
    super::dispatch(sp, exception, frame)
}

pub(super) const SVC: u32 = 11;
