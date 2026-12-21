//! Common client actions for R13 copied values and R14 borrowed buffers.
#![cfg_attr(target_os = "none", no_std, no_main)]
#![allow(dead_code)]
use core::hint::black_box;
#[cfg(not(legacy))]
mod lease;
#[cfg(legacy)]
mod sampler;
#[cfg(legacy)]
use sampler::{Device, Packet, Tagged};
#[cfg(ring)]
use tinkertoy_rs::request::Ring as Fifo;
#[cfg(shift)]
use tinkertoy_rs::request::Shift as Fifo;
#[cfg(not(legacy))]
use tinkertoy_rs::transfer::*;

#[cfg(legacy)]
type Value = Packet<tinkertoy_rs::identity::Ticket>;
#[cfg(legacy)]
type App = sampler::Sampler<Tagged, Fifo<Value>, Device<Value>>;
#[cfg(single)]
type Mode = OneShot;
#[cfg(drain)]
type Mode = Draining;
#[cfg(tagged)]
type Mode = Tagged;
#[cfg(not(legacy))]
type App<'a> = lease::Sampler<'a, Mode, Fifo<<Mode as Protocol>::Record>>;

#[cfg(legacy)]
#[no_mangle]
pub static OBJECT_BYTES: u32 = core::mem::size_of::<App>() as u32;
#[cfg(not(legacy))]
#[no_mangle]
pub static OBJECT_BYTES: u32 = core::mem::size_of::<App<'static>>() as u32;

fn exercise(mut input: u32) -> u32 {
    #[cfg(legacy)]
    let mut a = App::new();
    #[cfg(not(legacy))]
    let mut bytes = [0];
    #[cfg(not(legacy))]
    let mut a = App::new(&mut bytes);
    black_box(&mut a);
    let mut digest = 0u32;
    #[cfg(not(target_os = "none"))]
    let mut oracle = None;
    for _ in 0..8 {
        let op = black_box(input) & 3;
        let value = (input >> 8) as u8;
        #[cfg(legacy)]
        {
            assert!(a.start(value));
            a.tick();
            if op == 1 {
                a.cancel();
            } else if op == 2 {
                a.restart();
            }
            a.tick();
            a.tick();
        }
        #[cfg(not(legacy))]
        {
            a.start().unwrap();
            if op == 1 {
                a.cancel();
            } else if op == 2 {
                a.restart();
            }
            assert!(a.write(value));
            if op == 3 {
                assert!(a.stop() && a.release());
            }
            assert!(a.signal() == Notice::Queued);
            if op != 3 {
                assert!(a.stop() && a.release());
            }
            #[cfg(drain)]
            if op == 1 || op == 2 {
                assert!(a.drain());
            }
        }
        #[cfg(legacy)]
        let (done, (task, sample)) = (a.deliver(), a.state());
        #[cfg(not(legacy))]
        let (done, (task, _, sample)) = (a.dispatch(|_, _| {}), a.state());
        black_box(&mut a);
        #[cfg(not(target_os = "none"))]
        {
            let commit = op == 0 || op == 3;
            if commit {
                oracle = Some(value)
            } else if op == 2 {
                oracle = None
            }
            assert_eq!((task, done, sample), (1, commit, oracle));
        }
        digest = digest.rotate_left(7)
            ^ black_box((task as u32) << 16 | (done as u32) << 12 | sample.map_or(256, u32::from));
        input = input.rotate_right(2);
    }
    digest
}
#[cfg(target_os = "none")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
#[cfg(target_os = "none")]
#[no_mangle]
pub extern "C" fn probe(input: u32) -> u32 {
    black_box(&OBJECT_BYTES);
    exercise(input)
}
#[cfg(not(target_os = "none"))]
fn main() {
    for word in 0..65536u32 {
        exercise(word);
    }
}
