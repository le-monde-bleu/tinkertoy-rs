#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
#![no_main]
use core::arch::global_asm;
use core::mem::MaybeUninit;
use core::ptr::addr_of_mut;
use tinkertoy_rs::{
    scheduler::{Event, Multi},
    task::{Call, X86Call, X86Frame},
};
global_asm!(
    include_str!("../platforms/ia32/boot.s"),
    include_str!("probe.s"),
    include_str!("../platforms/ia32/traps.s"),
    options(raw)
);
#[path = "../platforms/ia32/mod.rs"]
mod cpu;
#[path = "../platforms/io.rs"]
#[allow(dead_code)]
mod io;
#[path = "../boards/pc/mod.rs"]
#[allow(dead_code)]
mod pc;
use cpu::stop;
use io::Serial;

use pc::*;
extern "C" {
    static stack_a_top: u8;
    static user_top: u8;
    static mut done: u8;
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
    // Wake only queues B. A must enable IRQs before the PIT dispatches B.
    tasks: Multi<2, 1, false>,
    saved: [u32; 2],
    ticks: u32,
}
static mut CPU: MaybeUninit<Cpu> = MaybeUninit::uninit();
#[no_mangle]
unsafe extern "C" fn setup(second: u32) {
    // SAFETY: assembly calls setup once before LIDT.
    unsafe { cpu::configure() };
    pc::configure();
    let initial = initial_cpu(second);
    unsafe { addr_of_mut!(CPU).write(MaybeUninit::new(initial)) }
}
fn initial_cpu(second: u32) -> Cpu {
    let mut tasks = Multi::new(1);
    tasks.handle(Event::Create(0, 0)).unwrap();
    tasks.handle(Event::Create(1, 0)).unwrap();
    Cpu {
        received: false,
        tasks,
        saved: [0, second],
        ticks: 0,
    }
}
#[no_mangle]
unsafe extern "C" fn route(address: u32, vector: u32) -> u32 {
    // SAFETY: non-reentrant interrupt stub, after setup. Faults never
    // dereference an error-code frame as a normal saved context.
    let cpu = unsafe { (*addr_of_mut!(CPU)).assume_init_mut() };
    match vector {
        pc::TIMER | cpu::SVC => dispatch(cpu, unsafe { &mut *(address as *mut X86Frame) }, vector),
        _ => other_interrupt(cpu, address, vector),
    }
}
fn other_interrupt(cpu: &mut Cpu, address: u32, vector: u32) -> u32 {
    match vector {
        3 => {
            write(b"TRAP ");
            return address;
        }
        pc::UART_VECTOR => {
            if Com.read() == Some(b'Z') {
                cpu.received = true;
            }
            ack();
            return address;
        }

        33..=47 => {
            if vector >= 40 {
                ack_slave()
            }
            ack();
            return address;
        }
        _ => {
            write(b"FAULT ");
            Com.write(&[vector as u8 + 64]);
            stop()
        }
    }
}
fn dispatch(cpu: &mut Cpu, frame: &mut X86Frame, vector: u32) -> u32 {
    let address = frame as *mut X86Frame as u32;
    let id = cpu.tasks.current().unwrap();
    cpu.saved[id] = address;

    let event = if vector == 32 {
        ack();
        cpu.ticks = cpu.ticks.wrapping_add(1);
        Event::Tick
    } else {
        let ring = frame.cs & 3;
        let mut first = [0];
        let args: &[u32] = if id == 0 && (frame.eax == 1 || frame.eax == 5) {
            let tail = address + core::mem::size_of::<X86Frame>() as u32;
            let (base, top) = if ring == 3 {
                (
                    // SAFETY: the CPU pushes the old ESP after a ring transition.
                    unsafe { (tail as *const u32).read() },
                    core::ptr::addr_of!(user_top) as u32,
                )
            } else {
                (tail, core::ptr::addr_of!(stack_a_top) as u32)
            };
            assert!(base >= top - 4096 && base <= top);
            // SAFETY: suspended probe task, within the bounds checked above.
            let bytes =
                unsafe { core::slice::from_raw_parts(base as *const u8, (top - base) as usize) };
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
                    kvprintf(fmt, &mut List { base, bytes, next }, |b| Com.write(&[b]))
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
                // SAFETY: single-byte assembly completion flag in boot.s.
                unsafe { addr_of_mut!(done).write_volatile(1) };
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
