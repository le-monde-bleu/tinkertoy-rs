//! IA-32 interrupt gates and checked stack-local service arguments.
use super::{require, Trap, Window};
use core::arch::{asm, global_asm};
mod pc;
pub(super) use pc::{configure, fatal};
global_asm!(include_str!("boot.s"), options(raw));
#[repr(C)]
#[derive(Default)]
struct Frame {
    edi: u32,
    esi: u32,
    ebp: u32,
    esp: u32,
    ebx: u32,
    edx: u32,
    ecx: u32,
    eax: u32,
    eip: u32,
    cs: u32,
    eflags: u32,
}
pub(super) const F: usize = core::mem::size_of::<Frame>();
pub(super) const ALIGN: usize = 4;
type Region = Window<F, ALIGN>;
pub(super) fn ready() {
    pc::out(0x2f8, b'R')
}
pub(super) fn enable(rx: bool, timer: bool) {
    pc::out(0x21, 0xff ^ (timer as u8) ^ ((rx as u8) << 4))
}
pub(super) fn read_byte() -> Option<u8> {
    (pc::input(0x3fd) & 1 != 0).then(|| pc::input(0x3f8))
}
pub(super) fn service(mut id: u32, words: [usize; 3]) -> u32 {
    // SAFETY: same interrupt ABI. EDI must survive pushad/popad.
    #[cfg(feature = "register-probe")]
    {
        let mut marker = 0x51ab_724du32;
        unsafe { asm!("int 255", inout("eax") id, in("edx") words.as_ptr(), inout("edi") marker) }
        require(marker == 0x51ab_724d);
    }
    #[cfg(not(feature = "register-probe"))]
    unsafe {
        asm!("int 255",inout("eax")id,in("edx")words.as_ptr())
    }
    id
}
pub(super) unsafe fn frame(top: usize, entry: usize, w: Region) -> usize {
    let sp = (top & !15).checked_sub(4 + F).unwrap();
    require(w.frame(sp));
    // SAFETY: exclusive fresh stack, SysV entry ESP+4 aligned to 16.
    unsafe {
        (sp as *mut Frame).write(Frame {
            eip: entry as u32,
            cs: 8,
            eflags: 0x202,
            ..Default::default()
        })
    };
    sp
}
pub(super) unsafe fn decode(
    w: Region,
    sp: usize,
    vector: u32,
    rx: bool,
    timer: bool,
    policy: &impl super::Policy,
    current: usize,
) -> Option<(Trap, u32)> {
    match vector {
        32 if timer => return Some((Trap::Tick, 0)),
        36 if rx => return Some((Trap::Receive, 0)),
        255 => {}
        _ => {
            pc::write(b"FAULT");
            pc::out(0x3f8, vector as u8);
            pc::stop()
        }
    }
    // SAFETY: serialized entry, checked ESP and aligned argument array.
    let f = unsafe { &mut *(sp as *mut Frame) };
    let ptr = f.edx as usize;
    require(ptr % 4 == 0 && w.payload(sp, ptr, 12));
    let [a, b, _] = unsafe { (ptr as *const [usize; 3]).read() };
    match f.eax {
        4 => {
            // SAFETY: checked frame and arguments, tagged buffers originate in read_exact.
            if let Some(result) =
                unsafe { super::copy_reply(w, sp, a as *mut u8, b, policy, current) }
            {
                f.eax = result;
                return None;
            }
            if !w.payload(sp, a, b) {
                f.eax = u32::MAX;
                return None;
            }
            // SAFETY: send lends its initialized byte until return from int 255.
            pc::write(unsafe { core::slice::from_raw_parts(a as *const u8, b) });
            f.eax = b as u32;
            None
        }
        0..=255 => Some((Trap::Service(f.eax as u8), a as u32)),
        _ => {
            f.eax = u32::MAX;
            None
        }
    }
}
pub(super) unsafe fn finish(sp: usize, r: Trap, value: u32) {
    if matches!(r, Trap::Service(_)) {
        // SAFETY: write to the original checked frame, never a policy-provided address.
        unsafe { (*(sp as *mut Frame)).eax = value }
    } else {
        pc::out(0x20, 32)
    }
}

pub(super) use pc::write;
pub(super) fn wait() {
    unsafe { asm!("hlt") }
}
