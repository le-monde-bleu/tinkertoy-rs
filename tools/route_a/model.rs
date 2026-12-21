//! Origin-based oracle: record the issue step even for untagged hardware.
//! The tested controller sees only its protocol's actual wire representation.
#![allow(dead_code)]
#[path = "lease.rs"]
mod lease;
pub(crate) use lease::Sampler;
use std::collections::VecDeque;
use tinkertoy_rs::{
    request::{Ring, Shift},
    transfer::{Draining, Notice, OneShot, Phase, Protocol, Refusal, Tagged, Transport},
};

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Tag,
    Single,
    Drain,
}
#[derive(Default)]
struct History {
    issued: usize,
    waiter: Option<usize>,
    writer: Option<usize>,
    held: Option<usize>,
    produced: Vec<usize>,
    consumed: Vec<usize>,
    fenced: usize,
    values: [u8; 8],
    fifo: VecDeque<usize>,
    sample: Option<u8>,
}
impl History {
    fn reusable(&self, m: Mode) -> bool {
        self.waiter.is_none()
            && self.held.is_none()
            && (self.issued == self.fenced
                || m == Mode::Tag
                || m == Mode::Single && self.consumed.contains(&self.issued))
    }
    fn state(&self, m: Mode) -> (usize, Phase, Option<u8>) {
        let phase = if self.waiter.is_some() {
            Phase::Waiting
        } else if self.reusable(m) {
            Phase::Free
        } else {
            Phase::Retiring
        };
        (usize::from(self.waiter.is_none()), phase, self.sample)
    }
    fn event(&mut self, m: Mode, op: u8, time: usize) -> u8 {
        let open = !self.reusable(m);
        let id = self.issued;
        match op {
            b'S' => {
                if open {
                    return 0;
                }
                self.issued = time;
                self.waiter = Some(time);
                self.writer = Some(time);
                self.held = Some(time);
            }
            b'W' => {
                let Some(w) = self.writer else { return 0 };
                self.values[w] = time as u8;
            }
            b'H' => return self.writer.take().is_some() as u8,
            b'B' => return (self.writer.is_none() && self.held.take().is_some()) as u8,
            b'C' => return self.waiter.take().is_some() as u8,
            b'K' => {
                self.waiter = None;
                self.sample = None;
            }
            b'E' => {
                if !open || m == Mode::Single && self.produced.contains(&id) {
                    return 0;
                }
                if self.fifo.len() == 2 {
                    return 2;
                }
                self.produced.push(id);
                self.fifo.push_back(id);
            }
            b'P' => {
                if let Some(origin) = self.fifo.pop_front() {
                    self.consumed.push(origin)
                }
                if self.waiter != Some(id) || self.held.is_some() || !self.consumed.contains(&id) {
                    return 0;
                }
                self.sample = Some(self.values[id]);
                self.waiter = None;
                self.fenced = id;
                if m == Mode::Drain {
                    self.fifo.clear()
                }
            }
            b'X' => {
                if self.waiter.is_some() || self.held.is_some() || (m == Mode::Drain && !open) {
                    return 0;
                }
                self.fenced = id;
                self.fifo.clear();
            }
            _ => unreachable!(),
        }
        1
    }
}
const OPS: &[u8] = b"SWHBCKEPX";

fn explore<P: Protocol, Q: Transport<P::Record>>(
    mode: Mode,
    name: &str,
    depth: usize,
    recover: fn(&mut Sampler<'_, P, Q>) -> bool,
) {
    let count = OPS.len().pow(depth as u32);
    let mut late = 0u64;
    let mut callbacks = 0u64;
    let mut denied = 0u64;
    for word in 0..count {
        let mut b = [0];
        let mut app = Sampler::<P, Q>::new(&mut b);
        let mut h = History::default();
        let mut input = word;
        for t in 1..=depth {
            let op = OPS[input % OPS.len()];
            input /= OPS.len();
            let expected = h.event(mode, op, t);
            let mut observed = None;
            let got = match op {
                b'S' => match app.start() {
                    Ok(()) => 1,
                    Err(Refusal::Busy) => {
                        denied += 1;
                        0
                    }
                    Err(_) => panic!("unexpected exhaustion"),
                },
                b'W' => {
                    let ok = app.write(t as u8);
                    if ok && h.waiter.is_none() {
                        late += 1
                    }
                    ok as u8
                }
                b'H' => app.stop() as u8,
                b'B' => app.release() as u8,
                b'C' => app.cancel() as u8,
                b'K' => {
                    app.restart();
                    1
                }
                b'E' => match app.signal() {
                    Notice::Queued => 1,
                    Notice::Backpressure => 2,
                    Notice::Closed => 0,
                },
                b'P' => app.dispatch(|_, v| {
                    callbacks += 1;
                    observed = Some(v)
                }) as u8,
                b'X' => recover(&mut app) as u8,
                _ => unreachable!(),
            };
            assert_eq!(
                (got, app.state()),
                (expected, h.state(mode)),
                "{name} word={word} step={t}"
            );
            if op == b'P' {
                assert_eq!(observed, if expected == 1 { h.sample } else { None })
            }
        }
        // Under a stop + return + endpoint reset guarantee every prefix
        // must permit a fresh request. Never fabricate a return.
        app.cancel();
        app.stop();
        app.release();
        assert!(app.reset() && app.start().is_ok(), "{name} word={word}");
        assert!(app.write(99) && app.stop() && app.release() && app.signal() == Notice::Queued);
        assert!(app.dispatch(|_, v| assert_eq!(v, 99)));
        assert_eq!(app.state(), (1, Phase::Free, Some(99)));
    }
    println!(
        "{name},{depth},{count},{},{late},{callbacks},{denied},{count},0",
        count * depth
    );
}
pub fn run(depth: usize) {
    assert!((1..=7).contains(&depth));
    println!("mode,queue,depth,words,steps,cancelled_writes,commits,busy,recovered,divergences");
    macro_rules! pair {
        ($p:ty,$m:ident,$tag:literal,$method:ident) => {
            explore::<$p, Ring<_>>(Mode::$m, concat!($tag, ",ring"), depth, |app| app.$method());
            explore::<$p, Shift<_>>(Mode::$m, concat!($tag, ",shift"), depth, |app| {
                app.$method()
            });
        };
    }
    pair!(Tagged, Tag, "tagged", reset);
    pair!(OneShot, Single, "single", reset);
    pair!(Draining, Drain, "drain", drain);
}
fn main() {
    run(6)
}
