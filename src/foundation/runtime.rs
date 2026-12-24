//! Trusted fixed-stack bootstrap. No interrupts except synchronous SVC / INT.
//! Requires the audited linker layout, a single boot and bounded client stacks.
use super::{port::Stack, Console, Contexts, Program, Thread};
use core::{
    arch::{asm, global_asm},
    mem::MaybeUninit,
    ptr::{addr_of, addr_of_mut},
};
#[cfg(feature = "lm3s811")]
#[path = "arm.rs"]
#[allow(dead_code)]
mod io;
#[cfg(feature = "ia32")]
#[path = "pc_io.rs"]
mod io;
#[cfg(feature = "lm3s811")]
global_asm!(".set TT_GUARD,1", include_str!("switch.s"), options(raw));
#[cfg(feature = "ia32")]
global_asm!(
    ".set APP,1",
    ".set TT_GUARD,1",
    include_str!("boot.s"),
    options(raw)
);

extern "Rust" {
    fn tt_program() -> Program;
}
#[cfg(feature = "lm3s811")]
const SIZE: usize = 1024;
#[cfg(feature = "ia32")]
const SIZE: usize = 4096;
#[repr(C, align(16))]
struct Space([[u8; SIZE]; if cfg!(feature = "event-only") { 1 } else { 2 }]);
#[cfg_attr(feature = "lm3s811", link_section = ".stacks")]
static mut SPACE: MaybeUninit<Space> = MaybeUninit::uninit();
static mut TASKS: MaybeUninit<Program> = MaybeUninit::uninit();
static mut STATE: MaybeUninit<Contexts> = MaybeUninit::uninit();
fn base(i: usize) -> usize {
    addr_of!(SPACE) as usize + i * SIZE
}
// Only read by the stackless trap prefix, while dispatch cannot run.
#[no_mangle]
static mut TT_WINDOW: [usize; 2] = [0; 2];
fn arm_window(i: usize) {
    let bounds = super::port::save_window::<SIZE, FRAME, 32>(base(i)).unwrap();
    // SAFETY: only boot and the masked, non-reentrant switch path publish the next slot.
    unsafe { addr_of_mut!(TT_WINDOW).write_volatile(bounds) }
}
fn initial(i: usize) -> usize {
    let top = base(i) + SIZE;
    #[cfg(feature = "lm3s811")]
    let (sp, words) = {
        let mut f = [0u32; 16];
        f[14] = start as usize as u32 & !1;
        f[15] = 1 << 24;
        (top - 64, f)
    };
    #[cfg(feature = "ia32")]
    let (sp, words) = {
        let mut f = [0u32; 11];
        f[8] = start as usize as u32;
        f[9] = 8;
        f[10] = 2; // IF stays clear
        (top - 48, f)
    };
    // SAFETY: aligned, disjoint static slots. Only used before first restore.
    unsafe { (sp as *mut [u32; FRAME / 4]).write(words) }
    sp
}
#[cfg(feature = "lm3s811")]
const FRAME: usize = 64;
#[cfg(feature = "ia32")]
const FRAME: usize = 44;
fn write(bytes: &[u8]) {
    #[cfg(feature = "lm3s811")]
    io::send(io::CONSOLE, bytes);
    #[cfg(feature = "ia32")]
    io::write(bytes);
}
impl Console {
    pub fn write(&self, b: &[u8]) {
        write(b)
    }
}
impl Thread {
    pub fn write(&self, b: &[u8]) {
        write(b)
    }
    pub fn yield_now(&mut self) {
        trap(0)
    }
}
fn trap(code: u32) {
    // SAFETY: these synchronous traps preserve the saved integer context.
    #[cfg(feature = "lm3s811")]
    unsafe {
        asm!("svc 0",inout("r0") code=>_)
    }
    #[cfg(feature = "ia32")]
    unsafe {
        asm!("int 255",inout("eax") code=>_)
    }
}
fn halt() -> ! {
    loop {
        core::hint::spin_loop()
    }
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    write(b"PANIC");
    halt()
}
extern "C" fn start() -> ! {
    // SAFETY: boot initialized TASKS once. Copy both values before any yield.
    let (program, i) = unsafe {
        (
            addr_of!(TASKS).read().assume_init(),
            (*addr_of!(STATE)).assume_init_ref().running,
        )
    };
    match program {
        Program::Events(list) => {
            for f in list {
                f(&Console { _private: () })
            }
        }
        Program::Threads(tasks) | Program::Scheduled(tasks, _) => tasks[i](&mut Thread {
            _private: core::marker::PhantomData,
        }),
    }
    trap(1);
    halt()
}

#[cfg_attr(feature = "lm3s811", export_name = "boot")]
#[cfg_attr(feature = "ia32", export_name = "setup")]
extern "C" fn boot() -> usize {
    // SAFETY: trusted image shim supplies the exact Rust signature.
    let program = unsafe { tt_program() };
    // A thread image must never initialize a second frame in a single slot.
    if cfg!(feature = "event-only") && !matches!(program, Program::Events(_)) {
        halt()
    }
    #[cfg(feature = "ia32")]
    unsafe {
        extern "C" {
            static vectors: [u32; 49];
            static mut idt: [u64; 256];
        }
        // SAFETY: boot.s owns these slots, IF=0, LIDT follows setup.
        let entry = vectors[48] as u64;
        idt[255] = (entry & 65535) | (8 << 16) | (0x8e << 40) | ((entry >> 16) << 48);
    }
    let c = Contexts {
        saved: [
            None,
            (!matches!(program, Program::Events(_))).then(|| initial(1)),
        ],
        running: 0,
    };
    // SAFETY: only boot initializes storage before running the first task.
    unsafe {
        addr_of_mut!(TASKS).write(MaybeUninit::new(program));
        addr_of_mut!(STATE).write(MaybeUninit::new(c))
    }
    arm_window(0);
    initial(0)
}
#[cfg_attr(feature = "lm3s811", export_name = "handle")]
#[cfg_attr(feature = "ia32", export_name = "route")]
extern "C" fn dispatch(sp: usize, vector: usize) -> usize {
    #[cfg(feature = "lm3s811")]
    let (cause, index) = (super::port::Trap::arm(vector as u32), 8);
    #[cfg(feature = "ia32")]
    let (cause, index) = (super::port::Trap::ia32(vector as u32), 7);
    if cause != Some(super::port::Trap::Service) {
        halt()
    }
    // SAFETY: one CPU, no nested switches or callbacks in dispatch.
    let (c, program) = unsafe {
        (
            (*addr_of_mut!(STATE)).assume_init_mut(),
            addr_of!(TASKS).read().assume_init(),
        )
    };
    if !Stack::<SIZE, FRAME, 4>::new(base(c.running)).frame(sp) {
        halt()
    }
    // SAFETY: synchronous trap saved the initialized service register.
    let command = unsafe { *((sp as *const u32).add(index)) };
    if command > 1 {
        halt()
    }
    let select = match program {
        Program::Scheduled(_, f) => f,
        _ => super::rotate,
    };
    let next = c.switch(sp, command == 1, select).unwrap_or_else(|| {
        write(b"DONE\n");
        halt()
    });
    if !Stack::<SIZE, FRAME, 4>::new(base(c.running)).frame(next) {
        halt()
    }
    arm_window(c.running);
    next
}

#[cfg(feature = "timer")]
impl Thread {
    /// One synchronous timer event on the fixed board. No IRQ or scheduler
    /// callback while polling. A missing timer fails closed after a bounded poll.
    #[inline(never)]
    pub fn wait_tick(&mut self) -> bool {
        #[cfg(feature = "lm3s811")]
        {
            use io::{reg, set, Register::*};
            set(Timer, 0);
            set(Reload, 24999);
            set(Current, 0);
            set(Timer, 5);
            let fired = (0..1_000_000).any(|_| reg(Timer) & (1 << 16) != 0);
            set(Timer, 0);
            fired
        }
        #[cfg(feature = "ia32")]
        {
            // PIT channel 0, binary rate generator. IF remains clear.
            io::out(0x43, 0x34);
            io::out(0x40, 0xff);
            io::out(0x40, 0xff);
            let count = || {
                io::out(0x43, 0);
                u16::from_le_bytes([io::input(0x40), io::input(0x40)])
            };
            let first = count();
            (0..1_000_000).any(|_| first.wrapping_sub(count()) >= 1193)
        }
    }
}
