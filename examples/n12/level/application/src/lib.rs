#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Binding as Bind, Request::*, *};
#[cfg(all(feature = "coop", feature = "clock"))]
compile_error!("conflicting scheduling sources");
mod level;
use level::*;
#[cfg(feature = "threads")]
mod tasks;
#[cfg(feature = "threads")]
use tasks::worker;
#[cfg(feature = "lifecycle")]
mod dynamic;
#[cfg(feature = "lifecycle")]
use dynamic::{fresh, Engine};

pub struct System;
pub struct Map {
    #[cfg(feature = "lifecycle")]
    engine: Engine,
    #[cfg(feature = "threads")]
    packet: u32,
    result: u32,
    #[cfg(feature = "stats")]
    waiting: bool,
    received: bool,
    #[cfg(feature = "stats")]
    count: u8,
}
pub struct Statistics;
impl Injector<Map, usize> for Statistics {
    fn inject(&mut self, _m: &mut Map, _: usize, _: &mut usize) {
        #[cfg(feature = "stats")]
        if core::mem::take(&mut _m.waiting) {
            _m.count = _m.count.wrapping_add(1);
        }
    }
}
const THREADS: bool = cfg!(feature = "threads");
const ALL: u8 = if THREADS { 3 } else { 1 };
const ACK: u8 = 18;
const READ: u8 = 19;
#[cfg(feature = "threads")]
const SUBMIT: u8 = 16;
#[cfg(feature = "threads")]
const TAKE: u8 = 17;
#[cfg(feature = "coop")]
const YIELD: u8 = 20;
impl tt_dispatch::System for System {
    type Map = Map;
    type Hook = Statistics;
    const RX: bool = true;
    const TIMER: bool = cfg!(feature = "clock");
    #[cfg(feature = "threads")]
    const WORKER: Option<fn(&mut dyn Services) -> !> = Some(worker);
    const TABLE: &'static [Bind] = &[
        Bind(Receive, ALL, Local),
        #[cfg(feature = "clock")]
        Bind(Tick, ALL, Choose),
        Bind(
            Service(ACK),
            if THREADS { 2 } else { 1 },
            if THREADS { Park } else { Local },
        ),
        Bind(Service(READ), 1, Local),
        #[cfg(feature = "threads")]
        Bind(Service(SUBMIT), 1, WakePeer),
        #[cfg(feature = "threads")]
        Bind(Service(TAKE), 2, Local),
        #[cfg(feature = "coop")]
        Bind(Service(YIELD), 1, Choose),
    ];
    fn init() -> (Map, Statistics) {
        (
            Map {
                #[cfg(feature = "lifecycle")]
                engine: fresh(),
                #[cfg(feature = "threads")]
                packet: 0,
                result: 0,
                #[cfg(feature = "stats")]
                waiting: false,
                received: false,
                #[cfg(feature = "stats")]
                count: 0,
            },
            Statistics,
        )
    }
    fn start(io: &mut impl Input) -> ! {
        assert!(io.invoke(99, 0) == DENIED);
        assert!(io.invoke(READ, DENIED) == DENIED);
        #[cfg(feature = "threads")]
        assert!(io.invoke(TAKE, 0) == DENIED);
        io.send(0x73);
        let mut serial = 0u8;
        #[cfg(not(feature = "threads"))]
        let mut previous = 30;
        loop {
            match io.poll() {
                Some(Event::Byte(level)) => {
                    serial = serial.wrapping_add(1);
                    let packet = (1 << 24) | ((serial as u32) << 8) | level as u32;
                    #[cfg(feature = "threads")]
                    {
                        // The return word belongs to the interrupted caller, even after migration.
                        let marker = core::hint::black_box([packet; 4]);
                        assert!(io.invoke(SUBMIT, packet) == packet);
                        #[cfg(feature = "coop")]
                        assert!(io.invoke(YIELD, 0) == 0);
                        assert!(core::hint::black_box(marker) == [packet; 4]);
                    }
                    #[cfg(not(feature = "threads"))]
                    {
                        let answer = decide(&mut previous, packet);
                        assert!(io.invoke(ACK, answer) == answer);
                    }
                    let result = loop {
                        let value = io.invoke(READ, 0);
                        assert!(value != DENIED);
                        if value != 0 {
                            break value;
                        }
                    };
                    emit(result, serial, |b| io.send(b));
                }
                Some(Event::Overrun) => io.send(0xff),
                _ => core::hint::spin_loop(),
            }
        }
    }
}
impl Mapper<Context> for Map {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context) -> usize {
        let value = c.argument(0).unwrap();
        match r {
            Receive => self.received = true,
            #[cfg(feature = "clock")]
            Tick => {}
            #[cfg(feature = "threads")]
            Service(SUBMIT) => {
                assert!(self.received && self.packet == 0);
                self.received = false;
                self.packet = value;
                c.reply(value)
            }
            #[cfg(feature = "threads")]
            Service(TAKE) => c.reply(self.packet),
            #[cfg(feature = "coop")]
            Service(YIELD) => {}
            Service(ACK) => {
                #[cfg(feature = "threads")]
                {
                    assert!(self.packet >> 8 == value >> 8 && self.packet != 0);
                    self.packet = 0;
                }
                #[cfg(not(feature = "threads"))]
                {
                    assert!(self.received);
                    self.received = false;
                }
                self.result = value;
                #[cfg(feature = "stats")]
                {
                    self.waiting = true;
                }
                c.reply(value)
            }
            Service(READ) if value == DENIED => return usize::MAX,
            Service(READ) => {
                let word = core::mem::take(&mut self.result);
                #[cfg(feature = "stats")]
                let word = if word != 0 {
                    word | ((self.count as u32) << 16)
                } else {
                    0
                };
                c.reply(word)
            }
            _ => return usize::MAX,
        }
        #[cfg(feature = "threads")]
        {
            self.schedule(r, c)
        }
        #[cfg(not(feature = "threads"))]
        {
            c.caller()
        }
    }
}
#[cfg(test)]
mod tests;
