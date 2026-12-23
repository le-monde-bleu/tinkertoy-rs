// Included with the frozen R31 oracle. This model observes only public results.
use tt_contracts::transfer::{
    Channel, Draining, Notice, OneShot, Phase, Protocol, Refusal, Tagged,
};

// Logical history: generation index, cancellation, returned, accepted notices,
// and the set of generations awaiting delivery. Never inspect Pending or Ticket.
fn channel<P: Protocol, Q: Transport<P::Record>>(mode: u8, depth: u32) -> usize {
    for word in 0..6usize.pow(depth) {
        let mut bytes = [0];
        let mut c = Channel::<P, 1, Q, 2>::new(&mut bytes).unwrap();
        let mut loan = c.submit().unwrap();
        loan.bytes()[0] = 41;
        let mut loan = Some(loan);
        let mut issued = 1u8;
        let mut live = true;
        let mut cancelled = false;
        let mut done = false;
        let mut emitted = false;
        let mut notices = std::collections::VecDeque::new();
        let mut held = true;
        let mut n = word;
        for step in 0..depth {
            let op = n % 6;
            n /= 6;
            let mut delivery = None;
            match op {
                0 => {
                    let expected = if !live || (mode == 1 && emitted) {
                        Notice::Closed
                    } else if notices.len() == 2 {
                        Notice::Backpressure
                    } else {
                        emitted = true;
                        notices.push_back(issued);
                        Notice::Queued
                    };
                    assert_eq!(c.advance_device(), expected, "emit {word}/{step}");
                }
                1 => {
                    assert_eq!(c.cancel(), live && !cancelled, "cancel {word}/{step}");
                    if live {
                        cancelled = true;
                    }
                }
                2 => {
                    if let Some(x) = loan.take() {
                        assert!(held);
                        c.give_back(x.stop()).unwrap();
                        held = false;
                    }
                }
                3 => {
                    if let Some(generation) = notices.pop_front() {
                        if live && generation == issued {
                            done = true;
                        }
                    }
                    if live && !held && done && !cancelled {
                        delivery = Some([40 + issued]);
                        live = false;
                        if mode == 2 {
                            notices.clear();
                        }
                    }
                    assert_eq!(c.poll(), delivery, "poll {word}/{step}");
                }
                4 => {
                    let allowed = !held && (!live || cancelled);
                    assert_eq!(c.reset(), allowed, "reset {word}/{step}");
                    if allowed {
                        live = false;
                        notices.clear();
                    }
                }
                _ => match c.submit() {
                    Ok(mut x) => {
                        assert!(!live && issued < 2, "submit {word}/{step}");
                        issued += 1;
                        live = true;
                        held = true;
                        cancelled = false;
                        emitted = false;
                        done = false;
                        assert_eq!(x.bytes()[0], 0);
                        x.bytes()[0] = 40 + issued;
                        assert!(loan.replace(x).is_none());
                    }
                    Err(e) => {
                        assert!(live || issued == 2);
                        assert_eq!(
                            e,
                            if live {
                                Refusal::Busy
                            } else {
                                Refusal::Exhausted
                            }
                        );
                    }
                },
            }
            if cancelled && !held && (mode == 0 || mode == 1 && done) {
                live = false;
            }
            let phase = if !live {
                Phase::Free
            } else if cancelled {
                Phase::Retiring
            } else {
                Phase::Waiting
            };
            assert_eq!(
                (c.phase(), c.returned()),
                (phase, !held),
                "state {word}/{step}"
            );
        }
    }
    6usize.pow(depth)
}

fn slots<B: Pool, const N: usize>(depth: u32) -> usize {
    let radix = N + 2;
    for word in 0..radix.pow(depth) {
        let mut p = B::default();
        let mut expected = [None; N];
        let mut n = word;
        for step in 0..depth {
            let op = n % radix;
            n /= radix;
            if op < 2 {
                let v = 78 + op as u8;
                let pos = p.put(v);
                assert_eq!(
                    pos.is_some(),
                    expected.contains(&None),
                    "space {word}/{step}"
                );
                if let Some(index) = pos {
                    assert_eq!(expected[index].replace(v), None, "alias {word}/{step}");
                }
            } else {
                assert_eq!(
                    p.take(op - 2),
                    expected[op - 2].take(),
                    "take {word}/{step}"
                );
            }
        }
        for (k, v) in expected.into_iter().enumerate() {
            assert_eq!(p.take(k), v, "final {word}/{k}");
        }
    }
    radix.pow(depth)
}

fn run_unit<Q: Transport<Key>, B: Pool, const N: usize>(unit: &str) -> usize {
    match unit {
        "fifo" => fifo::<Q>(),
        "protocol" => protocol::<Q>(),
        "exhaustion" => exhaustion::<Q>(),
        "pool" => slots::<B, N>(7),
        "handoff" => handoff::<Q, B, N>(),
        _ => unreachable!(),
    }
}

macro_rules! wire {
    ($queue:ident,$mode:expr,$depth:expr) => {
        match $mode {
            "Tagged" => channel::<Tagged, $queue<_>>(0, $depth),
            "Single" => channel::<OneShot, $queue<_>>(1, $depth),
            "Drain" => channel::<Draining, $queue<_>>(2, $depth),
            _ => panic!(),
        }
    };
}

macro_rules! dispatch {
    ($q:ident,$pool:expr,$mode:expr,$unit:expr) => {
        if $unit == "channel" {
            wire!($q, $mode, 6)
        } else {
            match $pool {
                "Slots" => run_unit::<$q<Key>, Slots, 2>($unit),
                "Tail" => run_unit::<$q<Key>, Tail<2>, 2>($unit),
                "Large" => run_unit::<$q<Key>, Tail<3>, 3>($unit),
                _ => panic!(),
            }
        }
    };
}

fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let args: Vec<_> = line.split_whitespace().collect();
        let (q, p, m) = (args[0], args[1], args[2]);
        let mut checked = 0;
        let now = Instant::now();
        for u in &args[3..] {
            checked += black_box(match q {
                "Ring" => dispatch!(Ring, p, m, *u),
                "Shift" => dispatch!(Shift, p, m, *u),
                _ => panic!(),
            });
        }
        println!("{} {}", checked, now.elapsed().as_nanos());
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tail() {
        assert_eq!(slots::<Tail<2>, 2>(3), 64);
        assert_eq!(slots::<Tail<3>, 3>(3), 125);
    }
    #[test]
    fn channels() {
        for m in ["Tagged", "Single", "Drain"] {
            assert_eq!(wire!(Ring, m, 3), 216);
            assert_eq!(wire!(Shift, m, 3), 216);
        }
    }
}
