//! R31 separate bounded trace oracle and validation units. No private control state.
#![forbid(unsafe_code)]
use iot_pool::Bitmap;
use std::hint::black_box;
use std::time::Instant;
use tinkertoy_rs::{interfaces::Pool, modules::Slots};
use tt_contracts::{
    request::{Queue, Ring, Shift},
    transfer::Transport,
};
use tt_control::WithQueue;
type Key = u16;

// History bits record accepted events, including the initial submission.
// 0 = not accepted, 1 = accepted, 2 = stage refused with the original value.
fn expected(history: &mut u16, op: u8) -> u8 {
    let seen = |n: u8| *history & (1 << n) != 0;
    let closed = seen(4) && (seen(5) || seen(6));
    let available = closed && !seen(6) && !seen(7);
    if op == 8 {
        return if available { 2 } else { 0 };
    }
    let allowed = if op == 7 {
        available
    } else {
        !closed
            && !seen(op)
            && match op {
                2 => !seen(3),
                3 => seen(2) || seen(6),
                4 => seen(3),
                5 => seen(2),
                6 => true,
                _ => false,
            }
    };
    if allowed {
        *history |= 1 << op;
    }
    allowed as u8
}

fn observe<Q: Transport<Key>>(s: &mut WithQueue<2, Q>, op: u8) -> u8 {
    match op {
        7 => match s.try_consume(1, Some) {
            Some((78, 78)) => 1,
            None => 0,
            other => panic!("{other:?}"),
        },
        8 => {
            let mut called = 0;
            assert_eq!(
                s.try_consume(1, |v| {
                    assert_eq!(v, 78);
                    called = 2;
                    None::<u8>
                }),
                None
            );
            called
        }
        _ => s.command(op, 1, 78) as u8,
    }
}

fn protocol<Q: Transport<Key>>() -> usize {
    for word in 0..7usize.pow(6) {
        let mut data = [[0]; 2];
        let mut s = WithQueue::<2, Q>::new(&mut data);
        assert!(s.command(1, 1, 0) && s.command(1, 2, 1));
        let mut history = 0;
        let mut code = word;
        for step in 1..=6 {
            let op = 2 + (code % 7) as u8;
            code /= 7;
            assert_eq!(
                observe(&mut s, op),
                expected(&mut history, op),
                "word={word} step={step}"
            );
        }
        // The other lane must not be silently dropped by a transition on lane 0.
        for op in [2, 5, 3, 4] {
            assert!(s.command(op, 2, 88));
        }
        assert_eq!(s.try_consume(2, Some), Some((88, 88)));
    }
    7usize.pow(6)
}
fn exhaustion<Q: Transport<Key>>() -> usize {
    let mut data = [[0]; 2];
    let mut s = WithQueue::<2, Q>::new(&mut data);
    for id in 1..=u16::MAX {
        for op in [1, 6, 3, 4] {
            assert!(s.command(op, id, 0));
        }
    }
    assert!(!s.command(1, 0, 0) && !s.command(1, 1, 0));
    u16::MAX as usize
}

fn keys() -> [Key; 2] {
    [1, 2]
}
fn fifo<Q: Queue<Key>>() -> usize {
    let values = keys();
    for word in 0..3usize.pow(8) {
        let mut x = word;
        let mut q = Q::default();
        let mut reference = std::collections::VecDeque::new();
        for _ in 0..8 {
            let op = (x % 3) as u16;
            x /= 3;
            if op == 0 {
                assert_eq!(q.pop(), reference.pop_front())
            } else {
                let allowed = reference.len() < 2;
                let val = values[op as usize - 1];
                if allowed {
                    reference.push_back(val);
                }
                assert_eq!(q.push(val), allowed);
            }
        }
        while let Some(v) = reference.pop_front() {
            assert_eq!(q.pop(), Some(v));
        }
        assert_eq!(q.pop(), None);
    }
    3usize.pow(8)
}

fn pool<B: Pool>() -> usize {
    for word in 0..4usize.pow(7) {
        let mut p = B::default();
        let mut slots = [None; 2];
        let mut w = word;
        for _ in 0..7 {
            let op = w % 4;
            w /= 4;
            if op < 2 {
                let v = 78 + op as u8;
                let r = p.put(v);
                assert_eq!(r.is_some(), slots.contains(&None));
                if let Some(i) = r {
                    assert_eq!(slots[i].replace(v), None);
                }
            } else {
                assert_eq!(p.take(op - 2), slots[op - 2].take());
            }
        }
        for (i, v) in slots.into_iter().enumerate() {
            assert_eq!(p.take(i), v);
        }
    }
    4usize.pow(7)
}

fn handoff<Q: Transport<Key>, B: Pool>() -> usize {
    for v in 0..=125 {
        for order in [[2, 3, 4, 5], [2, 3, 5, 4], [2, 5, 3, 4]] {
            let mut data = [[0]; 2];
            let mut s = WithQueue::<2, Q>::new(&mut data);
            let mut p = B::default();
            let a = p.put(8).unwrap();
            let b = p.put(9).unwrap();
            assert!(s.command(1, 1, 0) && s.command(6, 1, 0));
            assert!(!s.command(1, 2, 0));
            assert!(s.command(2, 1, 78) && s.command(3, 1, 0));
            assert!(!s.command(1, 2, 0) && s.command(4, 1, 0));
            assert!(s.command(1, 2, 0) && !s.command(5, 1, 0));
            for op in order {
                assert!(s.command(op, 2, v));
            }
            assert_eq!(s.try_consume(2, |n| p.put(n)), None);
            assert_eq!(p.take(b), Some(9));
            let (original, id) = s.try_consume(2, |n| p.put(n)).unwrap();
            assert_eq!((original, p.take(id), p.take(a)), (v, Some(v), Some(8)));
            assert_eq!(s.try_consume(2, Some), None);
        }
    }
    378
}

fn check<Q: Transport<Key>, B: Pool>(unit: &str) -> usize {
    match unit {
        "protocol" => protocol::<Q>(),
        "fifo" => fifo::<Q>(),
        "exhaustion" => exhaustion::<Q>(),
        "pool" => pool::<B>(),
        "handoff" => handoff::<Q, B>(),
        _ => panic!("unknown unit"),
    }
}

// The concrete queue functions use their real payloads. For Ticket, mint
// two distinct values through the public domain, never fabricate credentials.
fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let key = fields.next().unwrap();
        let units: Vec<_> = fields.collect();
        let now = Instant::now();
        let mut checked = 0;
        for &unit in &units {
            checked += black_box(match key {
                "00" => check::<Ring<Key>, Slots>(unit),
                "10" => check::<Shift<Key>, Slots>(unit),
                "01" => check::<Ring<Key>, Bitmap<2>>(unit),
                "11" => check::<Shift<Key>, Bitmap<2>>(unit),
                _ => panic!("unknown provider"),
            });
        }
        println!("{} {} {}", key, checked, now.elapsed().as_nanos());
    }
}
