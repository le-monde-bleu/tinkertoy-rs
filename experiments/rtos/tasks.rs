//! Application layer shared by the FreeRTOS and Zephyr comparison builds.
#![no_std]
use core::sync::atomic::{AtomicBool, AtomicU32, AtomicU8, Ordering::SeqCst};
use tinkertoy_rs::wire::*;
extern "C" {
    fn enable_rx();
    fn await_rx();
    fn input_stack() -> u32;
    fn pause_ms(ms: u32);
    fn signal_task(id: u32);
    fn await_task(id: u32);
}
static LEVEL: AtomicU32 = AtomicU32::new(if cfg!(actuator) { 1 } else { 0 });
static FLAG: AtomicBool = AtomicBool::new(false);
static FRAMES: [[AtomicU8; 32]; 3] = [const { [const { AtomicU8::new(0) }; 32] }; 3];
const UART: usize = 0x4000d000;
fn read(offset: usize) -> u32 {
    unsafe { ((UART + offset) as *const u32).read_volatile() }
}
fn send(data: &[u8]) {
    for &b in data {
        while read(0x18) & 32 != 0 {}
        unsafe { (UART as *mut u32).write_volatile(b as u32) }
    }
}
fn wake(id: u32) {
    unsafe { signal_task(id) }
}
fn sleep(ms: u32) {
    unsafe { pause_ms(ms) }
}
fn set(offset: usize, value: u32) {
    unsafe { ((UART + offset) as *mut u32).write_volatile(value) }
}
fn input() -> ! {
    set(0x30, 0);
    set(0x2c, 0x70);
    set(0x44, 0x7ff);
    set(0x30, 0x301);
    unsafe { enable_rx() }
    if !cfg!(gateway) {
        send(&message(cfg!(actuator) as u16, unsafe { input_stack() }))
    }
    let mut slot = 0;
    loop {
        let mut record = [0; 8];
        for index in 0..if cfg!(gateway) { 32 } else { 8 } {
            while read(0x18) & 16 != 0 {
                // Arm then recheck so arrival between the first read and unmask is safe.
                set(0x38, 16);
                if read(0x18) & 16 != 0 {
                    unsafe { await_rx() }
                }
                set(0x38, 0);
            }
            let b = read(0) as u8;
            if cfg!(gateway) {
                FRAMES[slot][index].store(b, SeqCst)
            } else {
                record[index] = b
            }
        }
        // The input thread has strictly lower priority than all handlers.
        // Each awakened handler consumes its buffer before input can run again.
        if cfg!(gateway) {
            wake(slot as u32 + 1);
            slot = (slot + 1) % 3
        } else {
            match decode(record) {
                Some((MOISTURE, v)) if cfg!(monitor) => LEVEL.store(v, SeqCst),
                Some((WATER, v)) if cfg!(actuator) => LEVEL.store(v, SeqCst),
                Some((DRY, _)) if cfg!(actuator) => wake(1),
                Some((WET, _)) if cfg!(actuator) => wake(3),
                _ => {}
            }
        }
    }
}
#[no_mangle]
pub extern "C" fn run_task(id: u32) -> ! {
    if id == 0 {
        input()
    }
    loop {
        if cfg!(monitor) && id == 1 {
            sleep(100);
            let w = if FLAG.load(SeqCst) {
                Watch::ForWet
            } else {
                Watch::ForDry
            };
            if let Some(kind) = w.sample(LEVEL.load(SeqCst)) {
                wake(if kind == DRY { 2 } else { 3 })
            }
            continue;
        }
        unsafe { await_task(id) }
        if cfg!(monitor) {
            FLAG.store(id == 2, SeqCst);
            send(&message(if id == 2 { DRY } else { WET }, 0))
        } else if cfg!(actuator) {
            match id {
                1 if LEVEL.load(SeqCst) == 0 => wake(2),
                1 => FLAG.store(true, SeqCst),
                2 => send(&message(EMPTY, 0)),
                3 if FLAG.swap(false, SeqCst) => send(&message(ACK, 0)),
                _ => {}
            }
        } else {
            let buf = core::array::from_fn(|i| FRAMES[id as usize - 1][i].load(SeqCst));
            let mut out = [0; 64];
            if let Some(n) = translate(&buf, &mut out) {
                send(&out[..n])
            }
        }
    }
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
