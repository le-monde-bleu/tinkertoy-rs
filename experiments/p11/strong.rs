//! P11 host fixture. Two requests share a single physical slot.
//! Completion carries a value; stop is independent trusted evidence.
#![forbid(unsafe_code)]
use std::collections::{HashSet, VecDeque};
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Phase {
    Free,
    Writing,
    Cancelled,
    Filled,
    Pending,
    Notified,
    Held,
    Committed,
}
use Phase::*;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Event {
    Issue,
    Cancel,
    Complete,
    Stop,
    Full,
    Notify,
    Claim,
    Fail,
    Commit,
    Ack,
}
use Event::*;
const EVENTS: [Event; 10] = [
    Issue, Cancel, Complete, Stop, Full, Notify, Claim, Fail, Commit, Ack,
];
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Default)]
struct Central {
    epoch: u8,
    busy: bool,
    cancel: bool,
    value: Option<u8>,
    stopped: bool,
    notice: bool,
    claimed: bool,
    committed: bool,
}
type View = (u8, Phase, Option<u8>);
impl Central {
    fn view(self) -> View {
        let p = if !self.busy {
            Free
        } else if self.cancel {
            Cancelled
        } else if self.committed {
            Committed
        } else if self.claimed {
            Held
        } else if self.notice {
            Notified
        } else if self.stopped {
            Pending
        } else if self.value.is_some() {
            Filled
        } else {
            Writing
        };
        (self.epoch, p, self.value)
    }
    fn step(&mut self, op: Event, t: u8) -> bool {
        if op == Issue {
            if self.busy || self.epoch >= 2 || t != self.epoch + 1 {
                return false;
            }
            *self = Self {
                epoch: t,
                busy: true,
                ..Self::default()
            };
            return true;
        }
        if !self.busy || self.epoch != t {
            return false;
        }
        match op {
            Cancel if !self.cancel && self.value.is_none() => self.cancel = true,
            Complete if !self.cancel && self.value.is_none() => self.value = Some(10 * t),
            Stop if self.cancel => {
                *self = Self {
                    epoch: t,
                    ..Self::default()
                }
            }
            Stop if self.value.is_some() && !self.stopped => self.stopped = true,
            Notify if self.stopped && !self.notice => self.notice = true,
            Claim if self.notice && !self.claimed => self.claimed = true,
            Fail if self.claimed && !self.committed => self.claimed = false,
            Commit if self.claimed && !self.committed => self.committed = true,
            Ack if self.committed => {
                *self = Self {
                    epoch: t,
                    ..Self::default()
                }
            }
            _ => return false,
        }
        true
    }
}
// Independent local protocol. Producer and delivery retain separate state.
// Faults affect exactly one component; normal builds use None.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Fault {
    None,
    EarlyFree,
    OldCompletion,
    LostNotice,
    RepeatClaim,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
struct Local {
    last: u8,
    writer: Option<(u8, Phase, Option<u8>)>,
    delivery: Option<(u8, Phase, u8)>,
}
impl Local {
    fn view(self) -> View {
        match (self.writer, self.delivery) {
            (None, None) => (self.last, Free, None),
            (Some(v), None) => v,
            (None, Some((id, p, v))) => (id, p, Some(v)),
            _ => panic!("two owners"),
        }
    }
    fn step(&mut self, op: Event, t: u8, f: Fault) -> bool {
        if let Some((id, p, v)) = self.writer {
            if t != id && !(op == Complete && f == Fault::OldCompletion && t < id) {
                return false;
            }
            self.writer = match (p, op) {
                (Writing, Cancel) if f == Fault::EarlyFree => None,
                (Writing, Cancel) => Some((id, Cancelled, None)),
                (Writing, Complete) => Some((id, Filled, Some(t * 10))),
                (Cancelled, Stop) => None,
                (Filled, Stop) => {
                    self.delivery = Some((id, Pending, v.unwrap()));
                    None
                }
                _ => return false,
            };
            return true;
        }
        if let Some((id, p, v)) = self.delivery {
            if t != id {
                return false;
            }
            let next = match (p, op) {
                (Pending, Full) if f == Fault::LostNotice => {
                    self.delivery = None;
                    return false;
                }
                (Pending, Notify) => Notified,
                (Notified, Claim) => Held,
                (Held, Claim) if f == Fault::RepeatClaim => Held,
                (Held, Fail) => Notified,
                (Held, Commit) => Committed,
                (Committed, Ack) => {
                    self.delivery = None;
                    return true;
                }
                _ => return false,
            };
            self.delivery = Some((id, next, v));
            return true;
        }
        if op != Issue || self.last >= 2 || self.last + 1 != t {
            return false;
        }
        self.last = t;
        self.writer = Some((t, Writing, None));
        true
    }
}
// Declarative reference relation. Missing edges reject without mutation.
fn expected(old: View, op: Event, t: u8) -> (bool, View) {
    let (id, p, v) = old;
    let edge = match (p, op) {
        (Free, Issue) if t == id + 1 && id < 2 => (t, Writing, None),
        _ if t != id => return (false, old),
        (Writing, Complete) => (id, Filled, Some(id * 10)),
        (Writing, Cancel) => (id, Cancelled, None),
        (Cancelled, Stop) | (Committed, Ack) => (id, Free, None),
        (Filled, Stop) => (id, Pending, v),
        (Pending, Notify) | (Held, Fail) => (id, Notified, v),
        (Notified, Claim) => (id, Held, v),
        (Held, Commit) => (id, Committed, v),
        _ => return (false, old),
    };
    (true, edge)
}
fn explore(f: Fault) {
    let init = (
        Central::default(),
        Local {
            last: 0,
            writer: None,
            delivery: None,
        },
    );
    let mut seen = HashSet::from([init]);
    let mut queue = VecDeque::from([(init, Vec::new())]);
    let (mut accepted, mut refused, mut depth) = (0, 0, 0);
    while let Some(((c, l), path)) = queue.pop_front() {
        depth = depth.max(path.len());
        for op in EVENTS {
            for t in 1..=2 {
                let (mut a, mut b) = (c, l);
                let oracle = expected(c.view(), op, t);
                let x = a.step(op, t);
                let y = b.step(op, t, f);
                assert_eq!((x, a.view()), oracle);
                if !x {
                    assert_eq!(a, c);
                    refused += 1
                } else {
                    accepted += 1
                }
                let mut trace = path.clone();
                trace.push((op, t));
                if (y, b.view()) != oracle {
                    assert_ne!(f, Fault::None);
                    println!(
                        "{f:?} shortest {trace:?} expected {oracle:?} observed {:?}",
                        (y, b.view())
                    );
                    return;
                }
                if !y {
                    assert_eq!(b, l)
                }
                if seen.insert((a, b)) {
                    queue.push_back(((a, b), trace))
                }
            }
        }
    }
    assert_eq!(f, Fault::None);
    assert_eq!(seen.len(), 17);
    println!("Central and Local: {} reachable pairs, max shortest depth {depth}, {accepted} accepted + {refused} rejected, 0 mismatches",seen.len());
}
fn main() {
    for f in [
        Fault::None,
        Fault::EarlyFree,
        Fault::OldCompletion,
        Fault::LostNotice,
        Fault::RepeatClaim,
    ] {
        explore(f)
    }
    let mut c = Central::default();
    let mut l = Local {
        last: 0,
        writer: None,
        delivery: None,
    };
    let mut commits = 0;
    for (op, t, ok) in [
        (Issue, 1, true),
        (Cancel, 1, true),
        (Issue, 2, false),
        (Stop, 1, true),
        (Issue, 2, true),
        (Complete, 1, false),
        (Complete, 2, true),
        (Cancel, 2, false),
        (Stop, 2, true),
        (Full, 2, false),
        (Notify, 2, true),
        (Notify, 2, false),
        (Claim, 2, true),
        (Fail, 2, true),
        (Claim, 2, true),
        (Commit, 2, true),
        (Commit, 2, false),
        (Ack, 2, true),
        (Ack, 2, false),
    ] {
        assert_eq!(c.step(op, t), ok);
        assert_eq!(l.step(op, t, Fault::None), ok);
        assert_eq!(c.view(), l.view());
        if op == Commit && ok {
            assert_eq!(c.value, Some(20));
            commits += 1
        }
    }
    assert_eq!(commits, 1);
    assert_eq!(c.view(), (2, Free, None));
    println!("19-event replay: B committed once, slot free, 2 generations exhausted");
}
