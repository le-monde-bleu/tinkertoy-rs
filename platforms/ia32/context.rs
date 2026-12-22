//! Same-privilege task frames. Only the serialized trap path borrows saved stacks.
use super::{bounds, require, top, COUNT, SIZE};
use core::{arch::asm, mem::size_of};
use tinkertoy_rs::task::X86Frame;
pub(super) fn frame(limit: usize, entry: usize) -> usize {
    // i386 SysV expects ESP+4 aligned to 16 on function entry. Tasks never return.
    let sp = (limit & !15)
        .checked_sub(4 + size_of::<X86Frame>())
        .unwrap_or_else(|| super::fatal());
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
pub(super) fn service(mut id: u32, words: [usize; 3]) -> u32 {
    unsafe { asm!("int 255",inout("eax") id,in("edx") words.as_ptr()) }
    id
}
pub(super) struct Request {
    pub(super) code: u32,
    pub(super) a: usize,
    pub(super) b: usize,
    #[cfg(lifecycle)]
    pub(super) c: usize,
}
impl Request {
    pub(super) fn read(sp: usize, id: usize) -> Self {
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
pub(super) fn region(sp: usize, id: usize, p: usize, n: usize) -> bool {
    sp <= top(id) - size_of::<X86Frame>()
        && p >= sp + size_of::<X86Frame>()
        && p.checked_add(n).is_some_and(|end| end <= top(id))
}
pub(super) fn frame_fits(sp: usize, id: usize) -> bool {
    id < COUNT && bounds::fits(sp, top(id) - SIZE, SIZE, size_of::<X86Frame>(), 4)
}
pub(super) fn reply(sp: usize, n: u32) {
    require(frame_fits(sp, sp.wrapping_sub(top(0) - SIZE) / SIZE));
    // SAFETY: called only for a suspended task's saved frame.
    unsafe { (*(sp as *mut X86Frame)).eax = n }
}

#[no_mangle]
unsafe extern "C" fn route(sp: usize, vector: u32) -> usize {
    // Interrupt gates serialize the single CPU. Never borrow a frame while replacing it.
    super::interrupt(sp, vector)
}
