//! Link-only Cortex-M3 microbenchmark, not a bootable image.
#![no_std]
#![no_main]
#![allow(dead_code)]
mod sampler;
use core::{hint::black_box, mem::size_of};
use sampler::*;
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
include!(env!("ROUTE_TYPES"));

#[no_mangle]
pub static OBJECT_BYTES: u32 = size_of::<App>() as u32;
#[no_mangle]
pub extern "C" fn probe(mut input: u32) -> usize {
    let mut app = App::new();
    black_box(&OBJECT_BYTES);
    black_box(&mut app);
    let mut sum = 0usize;
    for _ in 0..16 {
        let result = match black_box(input) & 7 {
            0 => app.start((input >> 8) as u8) as u8,
            1 => app.tick() as u8,
            2 => app.cancel(),
            3 => app.restart(),
            _ => app.deliver() as u8,
        };
        sum = sum.wrapping_add(black_box((result, app.state())).0 as usize);
        input = input.rotate_right(3);
    }
    sum
}
