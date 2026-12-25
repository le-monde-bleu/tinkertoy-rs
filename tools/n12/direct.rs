#![no_std]
#![forbid(unsafe_code)]
use tt_startup::{Console, Event};
mod level;
use level::*;
#[cfg(feature = "threads")]
use core::sync::atomic::{AtomicU32, Ordering::SeqCst};
#[cfg(feature = "threads")]
static SLOT: AtomicU32 = AtomicU32::new(0);

pub struct System;
impl tt_startup::System for System {
    const RX: bool = true;
    #[cfg(feature = "threads")]
    const WORKER: Option<fn(fn()) -> !> = Some(|pass| {
        let mut previous = 30;
        loop {
            SLOT.store(decide(&mut previous, SLOT.load(SeqCst)), SeqCst);
            pass();
        }
    });
    fn start(mut io: impl Console) -> ! {
        let mut serial = 0u8;
        #[cfg(not(feature = "threads"))]
        let mut previous = 30;
        #[cfg(feature = "stats")]
        let mut count = 0u8;
        io.send(0x73);
        loop {
            match io.poll() {
                Some(Event::Byte(v)) => {
                    serial = serial.wrapping_add(1);
                    let packet = (1 << 24) | ((serial as u32) << 8) | v as u32;
                    #[cfg(feature = "threads")]
                    let result = {
                        SLOT.store(packet, SeqCst);
                        io.yield_now();
                        SLOT.load(SeqCst)
                    };
                    #[cfg(not(feature = "threads"))]
                    let result = decide(&mut previous, packet);
                    #[cfg(feature = "stats")]
                    let result = {
                        count = count.wrapping_add(1);
                        result | ((count as u32) << 16)
                    };
                    emit(result, serial, |b| io.send(b))
                }
                Some(Event::Overrun) => io.send(0xff),
                _ => core::hint::spin_loop(),
            }
        }
    }
}
