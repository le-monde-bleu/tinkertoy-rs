#![no_std]
#![no_main]
use core::arch::{asm, global_asm};
use core::mem::MaybeUninit;
use core::ptr::addr_of_mut;
use tinkertoy_rs::{
    scheduler::{Event, Multi},
    task::{Call, X86Call, X86Frame},
};
global_asm!(include_str!("boot.s"), options(raw));
extern "C" {
    static vectors: [u32; 49];
    static mut idt: [u64; 256];
    static stack_a_top: u8;
    static user_top: u8;
    static mut done: u8;
}
fn out(port: u16, value: u8) {
    unsafe { asm!("out dx,al",in("dx")port,in("al")value) }
}
fn write(bytes: &[u8]) {
    for &b in bytes {
        out(0x3f8, b)
    }
}
fn input(port: u16) -> u8 {
    let b: u8;
    unsafe { asm!("in al,dx",in("dx")port,out("al")b) }
    b
}
// All read-only user data in this test is above the saved ESP in the active stack.
struct List<'a> {
    base: u32,
    bytes: &'a [u8],
    next: u32,
}
impl List<'_> {
    fn word_at(&self, p: u32) -> Option<u32> {
        let i = p.checked_sub(self.base)? as usize;
        if p % 4 != 0 {
            return None;
        }
        Some(u32::from_le_bytes(
            self.bytes.get(i..i.checked_add(4)?)?.try_into().ok()?,
        ))
    }
}
use tinkertoy_rs::print::{kvprintf, Arguments};
impl Arguments for List<'_> {
    fn word(&mut self) -> Option<u32> {
        let n = self.word_at(self.next)?;
        self.next += 4;
        Some(n)
    }
    fn string(&self, p: u32, limit: Option<usize>) -> Option<&[u8]> {
        let data = self.bytes.get(p.checked_sub(self.base)? as usize..)?;
        let n = data
            .iter()
            .position(|&b| b == 0)
            .or_else(|| limit.filter(|&n| n <= data.len()))?;
        Some(&data[..n])
    }
}
struct Cpu {
    received: bool,
    tasks: Multi<2, 1, true>,
    saved: [u32; 2],
    ticks: u32,
}
static mut CPU: MaybeUninit<Cpu> = MaybeUninit::uninit();
#[no_mangle]
unsafe extern "C" fn setup(second: u32) {
    for (index, &entry) in vectors.iter().enumerate() {
        let (n, flags) = match index {
            0..=31 => (index, 0x8f),
            48 => (255, 0xee),
            _ => (index, 0x8e),
        };
        idt[n] = (entry & 65535) as u64 | 8 << 16 | flags << 40 | ((entry >> 16) as u64) << 48;
    }
    let mut tasks = Multi::new(1);
    tasks.handle(Event::Create(0, 0)).unwrap();
    tasks.handle(Event::Create(1, 0)).unwrap();
    addr_of_mut!(CPU).write(MaybeUninit::new(Cpu {
        received: false,
        tasks,
        saved: [0, second],
        ticks: 0,
    }));
    // Remap both 8259s, enable IRQ0 and COM1 and program PIT channel 0 at ~100 Hz.
    for (port, byte) in [
        (0x20, 17),
        (0xa0, 17),
        (0x21, 32),
        (0xa1, 40),
        (0x21, 4),
        (0xa1, 2),
        (0x21, 1),
        (0xa1, 1),
        (0xa1, 255),
        (0x21, 238),
        (0x3fb, 3),
        (0x3fc, 11),
        (0x3f9, 1),
        (0x43, 0x36),
        (0x40, 0x9c),
        (0x40, 0x2e),
    ] {
        out(port, byte)
    }
}
#[no_mangle]
unsafe extern "C" fn route(address: u32, vector: u32) -> u32 {
    match vector {
        3 => {
            write(b"TRAP ");
            return address;
        }
        36 => {
            if input(0x3fd) & 1 != 0 && input(0x3f8) == b'Z' {
                (*addr_of_mut!(CPU)).assume_init_mut().received = true;
            }
            out(0x20, 32);
            return address;
        }
        32 | 255 => {}
        33..=47 => {
            if vector >= 40 {
                out(0xa0, 32)
            }
            out(0x20, 32);
            return address;
        }
        _ => {
            write(b"FAULT ");
            out(0x3f8, vector as u8 + 64);
            stop()
        }
    }
    let cpu = (*addr_of_mut!(CPU)).assume_init_mut();
    let id = cpu.tasks.current().unwrap();
    cpu.saved[id] = address;
    let frame = &mut *(address as *mut X86Frame);
    let event = if vector == 32 {
        out(0x20, 32);
        cpu.ticks = cpu.ticks.wrapping_add(1);
        Event::Tick
    } else {
        let ring = frame.cs & 3;
        let mut first = [0];
        let args: &[u32] = if id == 0 && (frame.eax == 1 || frame.eax == 5) {
            let tail = address + core::mem::size_of::<X86Frame>() as u32;
            let (base, top) = if ring == 3 {
                (
                    (tail as *const u32).read(),
                    core::ptr::addr_of!(user_top) as u32,
                )
            } else {
                (tail, core::ptr::addr_of!(stack_a_top) as u32)
            };
            assert!(base >= top - 4096 && base <= top);
            let bytes = core::slice::from_raw_parts(base as *const u8, (top - base) as usize);
            let mut list = List {
                base,
                bytes,
                next: frame.edx,
            };
            if frame.eax == 5 {
                frame.eax = (|| {
                    let format = list.word()?;
                    let next = list.word()?;
                    let fmt = list.string(format, None)?;
                    kvprintf(fmt, &mut List { base, bytes, next }, |b| out(0x3f8, b))
                        .ok()
                        .map(|n| n as u32)
                })()
                .unwrap_or(u32::MAX);
                return address;
            }
            first[0] = list.word().unwrap();
            &first
        } else {
            &[]
        };
        let mut call = X86Call { frame, args };
        match (ring, id, call.argument(0).unwrap()) {
            (0, 0, 1) => {
                call.reply(call.argument(1).unwrap() + 1);
                write(b"A>");
                Event::Yield
            }
            (0, 1, 2) => {
                write(b"B>");
                Event::Block
            }
            (0, 0, 3) => {
                write(b"A:42 ");
                Event::Wake(1)
            }
            (0, 1, 4) if cpu.ticks > 0 => {
                write(b"PIT EXIT ");
                addr_of_mut!(done).write_volatile(1);
                Event::Terminate
            }
            (3, 0, 6) => {
                write(b" RX?");
                call.reply(43);
                return address;
            }
            (3, 0, 7) => {
                if !cpu.received {
                    call.reply(0);
                    return address;
                }
                write(b" IRQ4 PASS\n");
                stop()
            }
            _ => panic!(),
        }
    };
    let next = cpu.tasks.handle(event).unwrap().unwrap();
    cpu.saved[next]
}
fn stop() -> ! {
    loop {
        unsafe { asm!("cli", "hlt") }
    }
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    write(b"PANIC");
    stop()
}
#[no_mangle]
extern "C" fn rust_eh_personality() {
    stop()
}
