#![no_std]
use core::mem::MaybeUninit;
use tinkertoy_rs::{
    schedule_profile,
    scheduler::{assembly::*, Multi, RoundRobin},
};
#[cfg(two)]
const N: usize = 2;
#[cfg(not(two))]
const N: usize = 4;
type Engine = Multi<N, 1, false, RoundRobin, Fifo<N>, (), ()>;
schedule_profile!(Profile { Create=>Keep, Block=>Standard, Wake=>Keep, Yield=>Standard, Terminate=>Standard });
type System = Assembler<Engine, Profile>;
static mut STORAGE: MaybeUninit<System> = MaybeUninit::uninit();
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
#[no_mangle]
pub extern "C" fn step(op: u32) -> u32 {
    // One UART driver, no interrupts. The first byte of every trial is reset.
    let ptr = core::ptr::addr_of_mut!(STORAGE).cast::<System>();
    if op == 0 {
        unsafe {
            ptr.write(Assembler::new(Engine::with_storage(
                (),
                RoundRobin,
                Fifo::default(),
            )))
        };
    }
    let s = unsafe { &mut *ptr };
    let r = match op {
        10 => s.send(Yield),
        11 => s.send(Block),
        12 => s.send(Terminate),
        i if i < N as u32 => s.send(Create(i as usize, 0)),
        i if (20..20 + N as u32).contains(&i) => s.send(Wake((i - 20) as usize)),
        _ => return 255,
    };
    match r {
        Ok(Some(id)) => id as u32,
        Ok(None) => 254,
        Err(_) => 255,
    }
}
