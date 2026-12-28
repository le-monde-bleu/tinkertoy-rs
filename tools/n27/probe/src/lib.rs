#![cfg(test)]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    identity::{Requests, Ticket},
    interaction::{
        CleanSession, Endpoint, Error, Message, OrderedBarrier, ResultKind::*, SingleTerminal,
    },
    request::{Ring, Shift},
    transfer::{Channel, Draining, Loan, Notice, OneShot, Phase, Tagged, Transport},
};

#[test]
fn terminal_and_ticks() {
    let mut link = Endpoint::<Tagged, Ring<Message>, true, 2>::connect::<CleanSession>();
    let a = link.begin(0, 3).unwrap();
    link.tick();
    let b = link.begin(1, 3).unwrap();
    link.tick();
    assert_eq!(link.receive(), None);
    link.tick();
    assert!(!link.cancel(0, a) && !link.response(a, 99));
    assert_eq!(link.receive().unwrap().result, Timeout);
    assert_eq!(link.receive(), None);
    assert!(link.response(b, 77));
    assert!(!link.cancel(1, b));
    link.tick();
    assert_eq!(link.receive().unwrap().result, Data(77));
    let c = link.begin(0, 1).unwrap();
    assert!(link.cancel(0, c));
    assert!(!link.response(c, 99));
    link.tick();
    assert_eq!(link.receive().unwrap().result, Cancelled);
    assert_eq!(link.receive(), None);
}
#[test]
fn isolation() {
    let mut once = Endpoint::<OneShot, Ring<Message>, false, 1>::connect::<SingleTerminal>();
    let id = once.begin(0, 1).unwrap();
    once.tick();
    assert_eq!(once.receive().unwrap().result, Timeout);
    assert!(!once.barrier(id));
    assert_eq!(once.begin(0, 2), Err(Error::Busy));
    assert!(!once.response(0, 33));
    assert!(once.begin(0, 1).is_ok() && once.response(0, 42));
    assert_eq!(once.receive().unwrap().result, Data(42));
    let mut ordered = Endpoint::<Draining, Shift<Message>, true, 1>::connect::<OrderedBarrier>();
    let id = ordered.begin(1, 2).unwrap();
    assert!(ordered.cancel(1, id));
    assert!(!ordered.response(0, 8) && !ordered.barrier(id + 1));
    ordered.tick();
    assert_eq!(ordered.begin(0, 1), Err(Error::Busy));
    assert!(ordered.barrier(id));
    assert!(ordered.begin(0, 1).is_ok());
    assert_eq!(ordered.receive().unwrap().result, Cancelled);
}
fn held<Q: Transport<Message>>() {
    let mut s = Endpoint::<Tagged, Q, true, 2>::connect::<CleanSession>();
    for _ in 0..2 {
        s.begin(0, 1).unwrap();
        s.tick();
    }
    let a = s.begin(0, 1).unwrap();
    let b = s.begin(1, 1).unwrap();
    assert!(s.response(b, 55));
    s.tick();
    assert_eq!(s.begin(0, 1), Err(Error::Busy));
    assert_eq!(s.receive().unwrap().id, 1);
    let c = s.begin(1, 1).unwrap();
    assert!(s.cancel(1, c));
    for (id, value) in [(2, Timeout), (b, Data(55)), (a, Timeout), (c, Cancelled)] {
        let m = s.receive().unwrap();
        assert_eq!((m.id, m.result), (id, value));
    }
    assert!(s.receive().is_none());
}
#[test]
fn refill() {
    held::<Ring<Message>>();
    held::<Shift<Message>>();
}

#[test]
fn crossed() {
    let mut x = [0];
    let mut y = [0];
    let mut a = Channel::<Tagged>::new(&mut x).unwrap();
    let mut b = Channel::<Tagged>::new(&mut y).unwrap();
    let mut w = a.submit().unwrap();
    let mut v = b.submit().unwrap();
    w.bytes()[0] = 7;
    v.bytes()[0] = 9;
    assert_eq!(b.advance_device(), Notice::Queued);
    let token = b.notification().unwrap();
    let stopped = b.give_back(w.stop()).unwrap_err();
    assert!(!a.returned() && !b.returned());
    a.give_back(stopped).unwrap();
    assert!(a.replay(token));
    assert_eq!(a.poll(), None);
    assert_eq!(a.advance_device(), Notice::Queued);
    assert_ne!(a.notification(), Some(token));
    b.give_back(v.stop()).unwrap();
    assert_eq!(b.poll(), Some([9]));
    assert_eq!(a.poll(), Some([7]));
    assert_eq!(a.poll(), None);
}

// R = return after stop, N = notice, P = poll. An early poll need not deliver.
#[test]
fn orders() {
    for actions in [b"RNP", b"RPN", b"NRP", b"NPR", b"PRN", b"PNR"] {
        let mut bytes = [0];
        let mut c = Channel::<Tagged>::new(&mut bytes).unwrap();
        let mut w = c.submit().unwrap();
        w.bytes()[0] = 42;
        let mut t = Some(w.stop());
        let mut got = None;
        for op in actions {
            match op {
                b'R' => c.give_back(t.take().unwrap()).unwrap(),
                b'N' => assert_eq!(c.advance_device(), Notice::Queued),
                _ => got = c.poll(),
            }
        }
        assert_eq!(got.is_some(), actions[2] == b'P');
        assert_eq!(got.or_else(|| c.poll()), Some([42]));
        assert_eq!(c.poll(), None);
        assert_eq!(c.phase(), Phase::Free);
    }
}

type Frame = [u8; 32];
#[derive(Clone, Copy, Debug, PartialEq)]
enum Policy {
    Raw,
    NotifyOnly,
    Reset,
    Retry,
}
struct Gateway<'a> {
    ports: [Channel<'a, Tagged, 32>; 2],
    writers: [Option<Loan<'a, 32>>; 2],
    frame: Option<Frame>,
    tx: Requests,
    attempt: Option<Ticket>,
    policy: Policy,
    refusals: usize,
}
impl<'a> Gateway<'a> {
    fn new(mem: &'a mut [Frame; 2], policy: Policy) -> Self {
        Self {
            ports: mem.each_mut().map(|b| Channel::new(b).unwrap()),
            writers: [None, None],
            frame: None,
            tx: Requests::new().unwrap(),
            attempt: None,
            policy,
            refusals: 0,
        }
    }
    fn ack(&mut self, t: Ticket, ok: bool) -> u8 {
        if !self.tx.accept(t) {
            return 0;
        }
        self.attempt = None;
        if ok {
            self.frame.take().unwrap()[0]
        } else {
            0
        }
    }
    fn step(&mut self, i: usize, op: u8, x: u8) -> u8 {
        let p = &mut self.ports[i];
        match op {
            1 => {
                let Ok(w) = p.submit() else {
                    return 0;
                };
                self.writers[i] = Some(w);
            }
            2 => {
                let Some(w) = self.writers[i].as_mut() else {
                    return 0;
                };
                w.bytes().fill(x);
            }
            3 => {
                if !p.cancel() {
                    return 0;
                }
                if self.policy == Policy::Reset {
                    p.reset();
                }
            }
            4 => {
                let Some(w) = self.writers[i].take() else {
                    return 0;
                };
                p.give_back(w.stop()).unwrap();
                if self.policy == Policy::Reset {
                    p.reset();
                }
            }
            5 => {
                if p.advance_device() != Notice::Queued {
                    self.refusals += 1;
                    return 0;
                }
            }
            6 => {
                if self.frame.is_some() {
                    return 0;
                }
                // One stale notice may precede the live notice in the two-entry ring.
                let result = p.poll();
                let Some(b) = (if result.is_none() && self.policy == Policy::Retry {
                    p.poll()
                } else {
                    result
                }) else {
                    return 0;
                };
                assert!(b.iter().all(|v| *v == b[0]));
                self.frame = Some(b);
                return b[0];
            }
            7 => {
                let Some(t) = self.attempt else {
                    return 0;
                };
                return self.ack(t, x != 0);
            }
            8 => {
                if self.frame.is_none() {
                    return 0;
                }
                let Some(t) = self.tx.begin() else {
                    return 0;
                };
                self.attempt = Some(t);
            }
            _ => return 0,
        }
        1
    }
    fn drive(&mut self, i: usize, op: u8, x: u8) -> u8 {
        // Flush only provably stale records before a first notification. A full
        // queue must reject first. Retry is a separate, bounded operation.
        let r = self.step(i, op, x);
        if matches!(self.policy, Policy::Retry | Policy::NotifyOnly) && op == 5 && r == 0 {
            let p = &mut self.ports[i];
            assert_eq!(p.phase(), Phase::Waiting);
            assert_eq!(p.notification(), None);
            for _ in 0..2 {
                assert_eq!(p.poll(), None);
            }
            return self.step(i, op, x);
        }
        r
    }
}
#[test]
fn prefix() {
    for mode in [Policy::Raw, Policy::Reset, Policy::Retry] {
        let mut mem = [[0; 32]; 2];
        let mut g = Gateway::new(&mut mem, mode);
        for _ in 0..2 {
            for op in [1, 2, 5, 3, 4] {
                assert_eq!(g.step(0, op, 7), 1)
            }
        }
        assert_eq!(g.step(0, 1, 0), 1);
        assert_eq!(g.step(0, 2, 8), 1);
        assert_eq!(g.drive(0, 5, 0), u8::from(mode != Policy::Raw));
        assert_eq!(g.refusals, usize::from(mode != Policy::Reset));
    }
}
#[test]
fn late_ack() {
    let mut mem = [[0; 32]; 2];
    let mut g = Gateway::new(&mut mem, Policy::Reset);
    for i in 0..2 {
        for op in [1, 2, 4, 5] {
            assert_eq!(g.step(i, op, 9 + i as u8), 1);
        }
    }
    assert_eq!(g.step(0, 6, 0), 9);
    assert_eq!(g.step(1, 6, 0), 0);
    assert_eq!(g.step(0, 8, 0), 1);
    let stale = g.attempt.unwrap();
    assert_eq!(g.step(0, 8, 0), 0);
    assert_eq!(g.step(0, 7, 0), 0);
    assert_eq!(g.step(0, 8, 0), 1);
    assert_eq!(g.ack(stale, true), 0);
    assert_eq!(g.step(0, 7, 1), 9);
    assert_eq!(g.step(1, 6, 0), 10);
}
#[test]
fn stale_before_live() {
    for policy in [Policy::NotifyOnly, Policy::Reset, Policy::Retry] {
        let mut mem = [[0; 32]; 2];
        let mut g = Gateway::new(&mut mem, policy);
        for op in [1, 2, 5, 3, 4, 1, 2, 4, 5] {
            assert_eq!(g.drive(0, op, 69), 1);
        }
        let got = g.drive(0, 6, 0);
        if policy == Policy::NotifyOnly {
            assert_eq!(got, 0);
            assert_eq!(g.drive(0, 6, 0), 69);
        } else {
            assert_eq!(got, 69);
        }
        assert_eq!(g.refusals, 0);
    }
}

#[cfg(not(miri))]
#[test]
fn stress() {
    let events = include_bytes!("../events.bin");
    assert_eq!(events.len(), 200000);
    for mode in [
        Policy::Raw,
        Policy::Reset,
        Policy::NotifyOnly,
        Policy::Retry,
    ] {
        let mut mem = [[0; 32]; 2];
        let mut g = Gateway::new(&mut mem, mode);
        let mut first = None;
        for (j, row) in events.chunks_exact(4).enumerate() {
            let r = g.drive(row[0] as usize, row[1], row[2]);
            if r != row[3] {
                first = Some((j + 1, row[3], r));
                break;
            }
        }
        println!("{mode:?} first={first:?} refused={}", g.refusals);
        if mode == Policy::Raw {
            assert_eq!(first, Some((1737, 1, 0)))
        } else if mode == Policy::NotifyOnly {
            assert_eq!(first, Some((2590, 69, 0)))
        } else {
            assert_eq!(first, None)
        }
    }
}
