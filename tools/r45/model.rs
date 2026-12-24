//! Breadth-first exploration of three finite abstractions. For each source
//! state, replay its shortest witness plus each outgoing edge on fresh Rust objects.
use super::*;
use std::{
    cell::Cell,
    collections::{HashSet, VecDeque},
    hash::Hash,
};
fn explore<S: Clone + Hash + Eq, A: Copy>(
    name: &str,
    n: usize,
    start: S,
    actions: Vec<A>,
    step: impl Fn(&S, A) -> (S, bool),
    check: impl Fn(&[(A, bool)], &S),
) {
    let mut seen = HashSet::from([start.clone()]);
    let mut q = VecDeque::from([(start, Vec::new())]);
    let (mut depth, mut rejected) = (0, 0);
    while let Some((s, path)) = q.pop_front() {
        depth = path.len();
        for &a in &actions {
            let (t, ok) = step(&s, a);
            if !ok {
                rejected += 1;
                assert!(s == t);
            }
            let mut trace = path.clone();
            trace.push((a, ok));
            check(&trace, &t);
            if seen.insert(t.clone()) {
                q.push_back((t, trace));
            }
        }
    }
    assert!(rejected > 0);
    println!(
        "FIX {name} {n} {} {} {rejected} {depth}",
        seen.len(),
        seen.len() * actions.len()
    );
}

thread_local!(static PICK:Cell<Option<Candidate>>=const{Cell::new(None)});
struct Pick;
impl Placement for Pick {
    fn suggest(_: View<'_>, _: usize) -> Option<Candidate> {
        PICK.get()
    }
}
#[derive(Clone, Copy)]
enum Op {
    Add(Option<Candidate>),
    Remove(usize),
}
fn arena<const N: usize>() {
    use Op::*;
    let mut ops = vec![
        Add(None),
        Add(Some(Candidate {
            start: usize::MAX - 7,
            length: 8,
        })),
        Add(Some(Candidate {
            start: 1,
            length: 8,
        })),
        Add(Some(Candidate {
            start: 0,
            length: 9,
        })),
    ];
    for i in 0..=N {
        ops.push(Remove(i * 8));
        for j in 0..=N {
            ops.push(Add(Some(Candidate {
                start: i * 8,
                length: j * 8,
            })))
        }
    }
    // Each occupied unit remembers the first unit of its allocation.
    explore(
        "ledger",
        N,
        [None; N],
        ops,
        |s, a| {
            let mut t = *s;
            match a {
                Add(Some(c))
                    if c.start < 8 * N
                        && c.start % 8 == 0
                        && c.length % 8 == 0
                        && c.length >= 8
                        && c.length <= 8 * N - c.start =>
                {
                    let i = c.start / 8;
                    let span = &mut t[i..i + c.length / 8];
                    if span.iter().all(Option::is_none) {
                        span.fill(Some(i));
                    }
                }
                Remove(i) if i / 8 < N && s[i / 8] == Some(i / 8) => {
                    for v in &mut t {
                        if *v == Some(i / 8) {
                            *v = None
                        }
                    }
                }
                _ => {}
            }
            (t, t != *s)
        },
        |path, t| {
            let mut book = Ledger::<N>::new(8 * N);
            for &(a, ok) in path {
                match a {
                    Add(p) => {
                        PICK.set(p);
                        assert_eq!(book.reserve::<Pick>(5, 4), p.filter(|_| ok));
                    }
                    Remove(i) => assert_eq!(book.remove(i).is_some(), ok),
                }
            }
            let mut units = [None; N];
            for r in book.view().occupied() {
                for v in &mut units[r.start / 8..(r.start + r.length) / 8] {
                    assert!(v.replace(r.start / 8).is_none())
                }
            }
            assert_eq!(&units, t);
        },
    );
}
fn stacks<const N: usize>() {
    // 0 absent, 1 ready, 2 blocked, 3 active, 4/5 held (ready/blocked).
    // Each ID has its own non-overlapping region. Global issue limit 4.
    explore(
        "stacks",
        N,
        ([0u8; N], 0u8),
        (0..N).flat_map(|i| (0..9).map(move |a| (i, a))).collect(),
        |(s, used), (i, a)| {
            let mut t = *s;
            let mut u = *used;
            let ok = match (s[i], a) {
                (0, 0) if u < 4 => {
                    t[i] = 1;
                    u += 1;
                    true
                }
                (1 | 2, 1) => {
                    t[i] = 2;
                    true
                }
                (1 | 2, 2) => {
                    t[i] = 1;
                    true
                }
                (1, 3) if !s.contains(&3) => {
                    t[i] = 3;
                    true
                }
                (3, 4) => {
                    t[i] = 1;
                    true
                }
                (1 | 2 | 4 | 5, 4) if !s.contains(&3) => true, // idempotent detach
                (1 | 2, 5) if u < 4 => {
                    t[i] += 3;
                    u += 1;
                    true
                }
                (4 | 5, 6) => {
                    t[i] -= 3;
                    true
                }
                (1 | 2, 7) => {
                    t[i] = 0;
                    true
                }
                _ => false,
            };
            ((t, u), ok)
        },
        |path, (t, _)| {
            let mut x = Stacks::<N, 4>::empty();
            let mut tickets: [Option<Writeback>; N] = std::array::from_fn(|_| None);
            for &((i, a), ok) in path {
                let before = x.instance(i);
                let got = if a == 0 {
                    x.bind(i, i * 8, 8).is_some()
                } else if let Some(k) = before {
                    match a {
                        1 | 2 => x.suspend(k, a == 1),
                        3 => x.enter(k, i * 8),
                        4 => x.detach(k, i * 8),
                        5 => {
                            if let Some(w) = x.hold(k) {
                                tickets[i] = Some(w);
                                true
                            } else {
                                false
                            }
                        }
                        6 => tickets[i]
                            .as_ref()
                            .is_some_and(|w| x.complete(w, |id| assert_eq!(id, i))),
                        7 => {
                            let r = x.retire(k);
                            if r {
                                assert!(!x.valid(k));
                            }
                            r
                        }
                        _ => x.enter(k, i * 8 + 8),
                    }
                } else {
                    false
                };
                assert_eq!(got, ok);
            }
            for (i, &v) in t.iter().enumerate() {
                assert_eq!(x.instance(i).is_some(), v != 0);
                if let Some(k) = x.instance(i) {
                    assert_eq!(x.ready(k), matches!(v, 1 | 2));
                }
            }
        },
    );
}

fn channel<const N: usize>() {
    // g = number of requests issued (environment bound 2), p = 0 idle,
    // 1 receiving, 2 ready, 3 cancelled, 4 stopped. l = request still held.
    explore(
        "channel",
        N,
        (0usize, 0, 0, false),
        (0..8).collect(),
        |s, a| {
            let (g, p, n, l) = *s;
            let t = match a {
                0 if p == 0 && g < 2 => (g + 1, 1, 0, true),
                1 | 2 if a == g && p == 1 => (g, if n + 1 == N { 2 } else { 1 }, n + 1, l),
                3 if l && p == 1 => (g, 3, n, l),
                4 | 5 if a == g + 3 && p == 3 => (g, 4, n, l),
                6 if l && (p == 2 || p == 4) => (g, 0, 0, false),
                7 if l => (g, p, n, false),
                _ => *s,
            };
            (t, t != *s)
        },
        |path, _| {
            let c = Channel::<N>::new();
            let mut r = None;
            let mut notices = vec![];
            let mut cancelled = false;
            for &(a, ok) in path {
                let got = match a {
                    0 => {
                        if notices.len() == 2 {
                            false
                        } else if let Some(x) = c.start() {
                            notices.push(x.notice());
                            r = Some(x);
                            cancelled = false;
                            true
                        } else {
                            false
                        }
                    }
                    1 | 2 => notices.get(a - 1).is_some_and(|x| x.byte(a as u8)),
                    3 => {
                        let b = r.as_ref().is_some_and(|x| x.cancel());
                        cancelled |= b;
                        b
                    }
                    4 | 5 => notices.get(a - 4).is_some_and(|x| x.stopped()),
                    6 => {
                        if let Some(x) = r.take() {
                            match x.retire() {
                                Ok(data) => {
                                    assert_eq!(data.is_none(), cancelled);
                                    if let Some(pkt) = data {
                                        assert_eq!(pkt.bytes(), &[notices.len() as u8; N]);
                                    }
                                    true
                                }
                                Err(x) => {
                                    r = Some(x);
                                    false
                                }
                            }
                        } else {
                            false
                        }
                    }
                    _ => {
                        if let Some(x) = r.take() {
                            forget(x);
                            true
                        } else {
                            false
                        }
                    }
                };
                assert_eq!(got, ok);
            }
        },
    );
}
#[test]
fn fixed_points() {
    arena::<2>();
    arena::<3>();
    arena::<4>();
    stacks::<2>();
    stacks::<3>();
    stacks::<4>();
    channel::<2>();
    channel::<3>();
    channel::<4>();
}
