//! Host only. Explore the reference graph, replay every edge on fresh production owners.
#![forbid(unsafe_code)]
use std::collections::{HashSet, VecDeque};
use tt_modules::services::{full::*, pool::Error};

#[derive(Clone, Copy, Debug)]
enum Op {
    Issue,
    Lend,
    Finish,
    Abort,
    Give,
    Cancel,
    Response,
    Stop,
    Notify,
    Claim,
    Fail,
    Commit,
    Ack,
}
use Op::*;
const OPS: [Op; 13] = [
    Issue, Lend, Finish, Abort, Give, Cancel, Response, Stop, Notify, Claim, Fail, Commit, Ack,
];

#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
enum WriterState {
    #[default]
    None,
    Offered,
    Active,
    Frozen,
    Returned,
    Discarded,
}
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
struct Record {
    generation: u8,
    busy: bool,
    producer: WriterState,
    cancelled: bool,
    accepted: bool,
    delivered: bool,
    held: bool,
    committed: bool,
    history: u8,
}
impl Record {
    fn clear(&mut self) {
        *self = Self {
            generation: self.generation,
            history: self.history,
            ..Self::default()
        }
    }
    fn view(&self, notified: bool) -> Phase {
        if !self.busy {
            Phase::Free
        } else if self.cancelled {
            Phase::Cancelled
        } else if self.committed {
            Phase::Committed
        } else if self.held {
            Phase::Held
        } else if notified {
            Phase::Notified
        } else if self.delivered {
            Phase::Pending
        } else if self.accepted {
            Phase::Filled
        } else {
            Phase::Writing
        }
    }
}
#[derive(Clone, Copy, Debug, Hash, PartialEq, Eq)]
struct Model<const S: usize> {
    records: [Record; S],
    notice: Option<usize>,
}
impl<const S: usize> Model<S> {
    fn step(&mut self, i: usize, op: Op) -> bool {
        let a = &mut self.records[i];
        if !a.busy {
            if !matches!(op, Issue) || a.generation == 2 {
                return false;
            }
            a.generation += 1;
            a.busy = true;
            a.producer = WriterState::Offered;
            return true;
        }
        let undecided = !a.cancelled && !a.accepted;
        match op {
            Lend if a.producer == WriterState::Offered => a.producer = WriterState::Active,
            Finish if a.producer == WriterState::Active => a.producer = WriterState::Frozen,
            Abort if a.producer == WriterState::Active => a.producer = WriterState::Discarded,
            Give if a.producer == WriterState::Frozen => a.producer = WriterState::Returned,
            Cancel if undecided => a.cancelled = true,
            Response
                if undecided
                    && matches!(a.producer, WriterState::Frozen | WriterState::Returned) =>
            {
                a.accepted = true
            }
            Stop if a.cancelled
                && matches!(a.producer, WriterState::Discarded | WriterState::Returned) =>
            {
                a.clear()
            }
            Stop if a.accepted && a.producer == WriterState::Returned && !a.delivered => {
                a.delivered = true
            }
            Notify if a.delivered && !a.committed && self.notice.is_none() => self.notice = Some(i),
            Claim if self.notice == Some(i) && !a.held => a.held = true,
            Fail if a.held => a.held = false,
            Commit if a.held => {
                assert_eq!(a.history & (1 << a.generation), 0);
                a.history |= 1 << a.generation;
                a.committed = true;
                a.held = false;
                self.notice = None
            }
            Ack if a.committed => a.clear(),
            _ => return false,
        }
        true
    }
}

fn replay<const S: usize>(path: &[(usize, Op)], expected: Model<S>) {
    let ch = Channel::<S, 1>::new();
    let mut f = Full::<S, 1, 2>::attach(&ch).unwrap();
    let mut keys = [None; S];
    let mut loans: [Option<Loan<'_, 1>>; S] = [const { None }; S];
    let mut sealed: [Option<Sealed<'_, 1>>; S] = [const { None }; S];
    let mut permits: [Option<Delivery<'_>>; S] = [const { None }; S];
    let mut count = [0u8; S];
    let mut model = Model {
        records: [Record::default(); S],
        notice: None,
    };
    for &(i, op) in path {
        let old = model.records[i];
        let accept = model.step(i, op);
        let generation = model.records[i].generation;
        let payload = 10 * i as u8 + generation;
        let actual = if matches!(op, Issue) {
            match f.issue(i, i as u8) {
                Ok(k) => {
                    assert_eq!(k.sequence(), 4 * u32::from(generation - 1));
                    if let Some(prev) = keys[i] {
                        assert!(
                            !f.cancel(prev, i as u8)
                                && !f.complete(prev, prev.sequence())
                                && !f.ack(prev, i as u8)
                        );
                    }
                    keys[i] = Some(k);
                    true
                }
                Err(e) => {
                    assert_eq!(
                        e,
                        if old.busy {
                            Error::Busy
                        } else {
                            Error::Exhausted
                        }
                    );
                    false
                }
            }
        } else if let Some(k) = keys[i] {
            match op {
                Lend => ch.lend(i, k.sequence()).is_some_and(|mut w| {
                    assert!(w.push(payload));
                    assert!(loans[i].replace(w).is_none());
                    true
                }),
                Finish => loans[i].take().is_some_and(|w| {
                    sealed[i] = Some(w.finish().ok().unwrap());
                    true
                }),
                Abort => loans[i].take().is_some_and(|w| {
                    w.abort();
                    true
                }),
                Give => sealed[i].take().is_some_and(|s| {
                    s.give();
                    true
                }),
                Cancel => f.cancel(k, i as u8),
                Response => f.complete(k, k.sequence()),
                Stop => f.confirm_stopped(k),
                Notify => f.notify(k),
                Claim => f.claim(k, i as u8).is_some_and(|d| {
                    assert!(permits[i].replace(d).is_none());
                    true
                }),
                Fail | Commit => permits[i].take().is_some_and(|d| {
                    let success = matches!(op, Commit);
                    let mut called = false;
                    let result = f.commit(d, |bytes| {
                        assert_eq!(bytes, &[payload]);
                        called = true;
                        if success {
                            count[i] += 1
                        }
                        success
                    });
                    assert!(called && result.ok() == Some(success));
                    true
                }),
                Ack => f.ack(k, i as u8),
                Issue => unreachable!(),
            }
        } else {
            false
        }; // no ticket or linear input exists
        assert_eq!(actual, accept, "{path:?}");
        assert_eq!(f.notice(), model.notice.and_then(|n| keys[n]));
        for j in 0..S {
            let a = model.records[j];
            assert_eq!(f.phase(j), Some(a.view(model.notice == Some(j))));
            assert_eq!(loans[j].is_some(), a.producer == WriterState::Active);
            assert_eq!(sealed[j].is_some(), a.producer == WriterState::Frozen);
            assert_eq!(permits[j].is_some(), a.held);
            assert_eq!(count[j] as u32, a.history.count_ones());
            if let Some(k) = keys[j] {
                assert_eq!(f.ack_pending(k), a.committed)
            }
        }
    }
    assert_eq!(model, expected)
}

fn explore<const S: usize>() {
    let init = Model {
        records: [Record::default(); S],
        notice: None,
    };
    let mut seen = HashSet::from([init]);
    let mut todo = VecDeque::from([(init, Vec::new())]);
    let (mut depth, mut accepted, mut refused) = (0, 0, 0);
    while let Some((m, path)) = todo.pop_front() {
        depth = depth.max(path.len());
        for slot in 0..S {
            for op in OPS {
                let mut n = m;
                if n.step(slot, op) {
                    accepted += 1
                } else {
                    refused += 1;
                    assert_eq!(n, m)
                }
                let mut trace = path.clone();
                trace.push((slot, op));
                replay(&trace, n);
                if seen.insert(n) {
                    todo.push_back((n, trace))
                }
            }
        }
    }
    assert!(seen.iter().any(|m| m
        .records
        .iter()
        .all(|r| r.generation == 2 && !r.busy && r.history == 6)));
    println!("slots={S} generations=2 notices=1 states={} shortest_max={depth} accepted={accepted} rejected={refused} mismatches=0",seen.len());
}
#[test]
fn bounded_full() {
    explore::<1>();
    explore::<2>();
}
