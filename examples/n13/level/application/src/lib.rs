#![no_std]
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Binding as Bind, Request::*, *};
use tt_protection::{Delivery, Ticket};
#[cfg(feature = "managed")]
use tt_protection::{Domain, FreeList, Linked, Task};

#[path = "../../../../n12/level/application/src/level.rs"]
mod level;
#[cfg(feature = "shift")]
type Queue = tt_protection::Shift<Ticket>;
#[cfg(not(feature = "shift"))]
type Queue = tt_protection::Ring<Ticket>;
type Flow<'a> = Delivery<'a, { cfg!(feature = "held") }, Queue>;

const SUBMIT: u8 = 16;
const TAKE: u8 = 17;
const ACK: u8 = 18;
const READ: u8 = 19;
pub struct System;
pub struct Map {
    sample: u32,
    reply: u32,
    received: bool,
    last: u16,
    #[cfg(feature = "stats")]
    count: u8,
    #[cfg(feature = "stats")]
    accepted: bool,
    #[cfg(feature = "managed")]
    tasks: Domain<FreeList<2>>,
    #[cfg(feature = "managed")]
    worker: Task,
}
pub struct Hook;
impl Injector<Map, usize> for Hook {
    fn inject(&mut self, _m: &mut Map, _: usize, _: &mut usize) {
        #[cfg(feature = "stats")]
        if core::mem::take(&mut _m.accepted) {
            _m.count = _m.count.wrapping_add(1);
        }
    }
}
impl tt_dispatch::System for System {
    type Map = Map;
    type Hook = Hook;
    const RX: bool = true;
    const WORKER: Option<fn(&mut dyn Services) -> !> = Some(worker);
    const TABLE: &'static [Bind] = &[
        Bind(Receive, 3, Local),
        Bind(Service(SUBMIT), 1, WakePeer),
        Bind(Service(TAKE), 2, Local),
        Bind(Service(ACK), 2, Park),
        Bind(Service(READ), 1, Local),
        #[cfg(feature = "stats")]
        Bind(Service(20), 1, Local),
    ];
    fn init() -> (Map, Hook) {
        #[cfg(feature = "managed")]
        let (tasks, worker) = {
            let mut t = Domain::new(FreeList::<2>::new(256), 256, Linked::default()).unwrap();
            let owner = t.register(1, || true).unwrap();
            #[cfg(feature = "probe")]
            {
                assert!(t.register(3, || false).is_err());
                assert!(t.current() == Some(owner) && !t.retire(owner));
            }
            let w = t.register(3, || true).unwrap();
            if t.current() != Some(w) {
                t.rotate()
            }
            assert!(w.slot() == 1 && t.park(w, 64) && t.current() == Some(owner));
            #[cfg(feature = "probe")]
            let w = {
                assert!(!t.retire(w) && t.saved(w) == Some(&64));
                assert!(t.discard(w) && t.retire(w) && !t.retire(w));
                let replacement = t.register(3, || true).unwrap();
                assert!(!t.wake(w) && replacement != w && t.park(replacement, 64));
                replacement
            };
            (t, w)
        };
        (
            Map {
                sample: 0,
                reply: 0,
                received: false,
                last: 0,
                #[cfg(feature = "stats")]
                count: 0,
                #[cfg(feature = "stats")]
                accepted: false,
                #[cfg(feature = "managed")]
                tasks,
                #[cfg(feature = "managed")]
                worker,
            },
            Hook,
        )
    }
    fn start(io: &mut impl Input) -> ! {
        let mut buffers = [[0]; 2];
        let mut flow = Flow::new(&mut buffers).unwrap();
        assert!(io.invoke(99, 0) == DENIED && io.invoke(TAKE, 0) == DENIED);
        io.send(0x73);
        let mut serial = 0u8;
        let mut previous = 30;
        loop {
            match io.poll() {
                Some(Event::Byte(v)) if v <= 125 => {
                    let Some(r) = flow.issue(0) else {
                        io.send(0xfe);
                        continue;
                    };
                    assert!(flow.write(r, v) && flow.notice(r) && flow.stop(r) && flow.give(r));
                    #[cfg(feature = "probe")]
                    assert!(flow.commit(r, |_| None).is_none());
                    let s = flow
                        .commit(r, |byte| {
                            let mut trial = previous;
                            Some(level::decide(&mut trial, byte as u32) as u8)
                        })
                        .unwrap();
                    previous = s.byte;
                    serial = serial.wrapping_add(1);
                    // Bits 31, 30..24, 23..8, 7..0: goal bit, byte+1, serial, sample/result.
                    let word = (((s.goal & 1) as u32) << 31)
                        | ((s.byte as u32 + 1) << 24)
                        | ((r.serial() as u32) << 8)
                        | s.byte as u32;
                    let saved = core::hint::black_box([word; 4]);
                    assert!(io.invoke(SUBMIT, word) == word);
                    assert!(core::hint::black_box(saved) == [word; 4]);
                    let result = io.invoke(READ, 0);
                    assert!(result >> 8 == word >> 8 && result as u8 == s.goal);
                    #[cfg(feature = "held")]
                    {
                        let mut echo = s;
                        echo.byte = (((result >> 24) & 127) - 1) as u8;
                        echo.goal = result as u8;
                        #[cfg(feature = "probe")]
                        {
                            let mut bad = echo;
                            bad.goal ^= 1;
                            assert!(!flow.ack(bad) && flow.pending() == Some(s));
                        }
                        #[cfg(feature = "probe")]
                        let other = {
                            let j = flow.issue(1).unwrap();
                            assert!(
                                flow.write(j, 24) && flow.stop(j) && flow.give(j) && flow.notice(j)
                            );
                            assert!(flow.commit(j, Some).is_none() && flow.pending() == Some(s));
                            j
                        };
                        assert!(flow.ack(echo));
                        #[cfg(feature = "probe")]
                        {
                            assert!(!flow.ack(echo));
                            let retry = flow.commit(other, Some).unwrap();
                            assert!(retry.byte == 24 && flow.ack(retry));
                            let cancelled = flow.issue(1).unwrap();
                            assert!(
                                flow.cancel(cancelled)
                                    && !flow.give(cancelled)
                                    && flow.issue(1).is_none()
                            );
                            assert!(
                                flow.stop(cancelled)
                                    && flow.give(cancelled)
                                    && !flow.notice(cancelled)
                            );
                        }
                    }
                    #[cfg(feature = "stats")]
                    let count = io.invoke(20, 0);
                    #[cfg(not(feature = "stats"))]
                    let count = 0;
                    level::emit(
                        (result & 255) | ((serial as u32) << 8) | (count << 16),
                        serial,
                        |b| io.send(b),
                    );
                }
                Some(Event::Overrun) | Some(Event::Byte(_)) => io.send(0xff),
                _ => core::hint::spin_loop(),
            }
        }
    }
}
impl Mapper<Context> for Map {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context) -> usize {
        let v = c.argument(0).unwrap();
        match r {
            Receive => self.received = true,
            Service(SUBMIT)
                if self.received
                    && self.sample == 0
                    && self.reply == 0
                    && ((v >> 8) as u16) > self.last
                    && (v & 255) <= 125
                    && ((v >> 24) & 127) == (v & 255) + 1 =>
            {
                #[cfg(feature = "managed")]
                assert!(self.tasks.wake(self.worker));
                self.last = (v >> 8) as u16;
                self.sample = v;
                self.received = false;
                c.reply(v)
            }
            Service(TAKE) => c.reply(self.sample),
            Service(ACK)
                if self.sample != 0
                    && self.sample >> 8 == v >> 8
                    && (v & 255) == (0xa0 | (self.sample >> 31)) =>
            {
                #[cfg(feature = "managed")]
                assert!(self.tasks.park(self.worker, 64));
                self.sample = 0;
                self.reply = v;
                #[cfg(feature = "stats")]
                {
                    self.accepted = true;
                }
                c.reply(v)
            }
            #[cfg(feature = "stats")]
            Service(20) => c.reply(self.count as u32),
            Service(READ) => c.reply(core::mem::take(&mut self.reply)),
            _ => return usize::MAX,
        }
        let next = match r {
            Service(ACK) | Service(SUBMIT) => c.peer().unwrap(),
            _ => c.caller(),
        };
        #[cfg(feature = "managed")]
        assert!(self.tasks.current().unwrap().slot() == next);
        next
    }
}
#[inline(never)]
fn worker(io: &mut dyn Services) -> ! {
    let mut previous = 30;
    loop {
        let packet = io.invoke(TAKE, 0);
        assert!(packet != 0 && packet != DENIED);
        let result = level::decide(&mut previous, packet);
        let saved = core::hint::black_box([result; 4]);
        #[cfg(feature = "probe")]
        {
            assert!(io.invoke(ACK, result ^ 1) == DENIED);
            assert!(io.invoke(ACK, result ^ 256) == DENIED);
            assert!(io.invoke(TAKE, 0) == packet);
        }
        let echo = io.invoke(ACK, result);
        assert!(core::hint::black_box(saved) == [echo; 4]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn retry_after_bad_reply() {
        let mut router = Router::<System>::boot();
        let sample = 0x9e00011d;
        let result = 0x9e0001a1;
        assert_eq!(router.dispatch(0, Receive, 0), (0, 0));
        assert_eq!(
            router.dispatch(0, Service(SUBMIT), sample ^ 0x1000000),
            (0, DENIED)
        );
        assert_eq!(router.dispatch(0, Service(SUBMIT), sample), (1, sample));
        for bad in [result ^ 1, result ^ 256, result ^ 0x1000000] {
            assert_eq!(router.dispatch(1, Service(ACK), bad), (1, DENIED));
            assert_eq!(router.dispatch(1, Service(TAKE), 0), (1, sample));
        }
        assert_eq!(router.dispatch(1, Service(ACK), result), (0, result));
        assert_eq!(router.dispatch(0, Service(READ), 0), (0, result));
        assert_eq!(router.dispatch(0, Service(READ), 0), (0, 0));
        assert_eq!(router.dispatch(0, Receive, 0), (0, 0));
        assert_eq!(router.dispatch(0, Service(SUBMIT), sample), (0, DENIED));
        assert_eq!(
            router.dispatch(0, Service(SUBMIT), sample + 256),
            (1, sample + 256)
        );
    }
}
