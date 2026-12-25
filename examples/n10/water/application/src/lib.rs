#![no_std]
#![forbid(unsafe_code)]
use core::sync::atomic::{AtomicU32, Ordering};
use tt_startup::{Console, Event};
pub struct System;

static COUNT: AtomicU32 = AtomicU32::new(0);

fn worker(pass: fn()) -> ! {
    loop {
        COUNT.fetch_add(1, Ordering::Relaxed);
        pass();
    }
}

impl tt_startup::System for System {
    const TIMER: bool = true;
    const RX: bool = true;
    const WORKER: Option<fn(fn()) -> !> = Some(worker);
    fn start(mut port: impl Console) -> ! {
        for n in 1..=3 {
            port.yield_now();
            assert_eq!(COUNT.load(Ordering::Relaxed), n);
        }
        while port.poll() != Some(Event::Tick) {
            core::hint::spin_loop()
        }
        port.send(0x73);
        let mut previous = 30;
        loop {
            match port.poll() {
                Some(Event::Byte(level)) => {
                    port.send(if previous >= 30 && level < 30 {
                        0xa1
                    } else {
                        0xa0
                    });
                    previous = level
                }
                Some(Event::Overrun) => port.send(0xff),
                _ => core::hint::spin_loop(),
            }
        }
    }
}
