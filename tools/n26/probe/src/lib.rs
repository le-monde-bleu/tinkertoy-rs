#![cfg(test)]
#![forbid(unsafe_code)]
use control::{ClosedSession, Session, Sessions};

fn pair<const N: usize>(f: impl FnOnce(&mut Sessions<N>, &mut ClosedSession<N>)) {
    let mut bytes = [[0]; N];
    f(
        &mut Sessions::new(&mut bytes),
        &mut ClosedSession::default(),
    );
}

fn command(a: &mut impl Session, b: &mut impl Session, op: u8, id: u16, v: u8) -> bool {
    let ok = a.command(op, id, v);
    assert_eq!(b.command(op, id, v), ok, "op={op} id={id} value={v}");
    ok
}

fn attempt(s: &mut impl Session, id: u16, accept: bool) -> (Option<u8>, Option<(u8, u8)>) {
    let mut seen = None;
    let result = s.try_consume(id, |v| {
        seen = Some(v);
        accept.then_some(v + 1)
    });
    (seen, result)
}

#[test]
fn retry_and_interleave() {
    pair::<2>(|a, b| {
        for (op, id, v, ok) in [
            (1, 0, 0, false),
            (1, 2, 0, false),
            (1, 1, 2, false),
            (1, 1, 0, true),
            (1, 2, 0, false),
            (1, 2, 1, true),
            (2, 2, 126, false),
            (2, 2, 125, true),
            (2, 1, 0, true),
            (5, 1, 0, true),
            (5, 1, 0, false),
            (3, 2, 0, true),
            (4, 2, 0, true),
            (3, 1, 0, true),
            (4, 1, 0, true),
            (5, 2, 0, true),
            (6, 2, 0, false),
        ] {
            assert_eq!(command(a, b, op, id, v), ok);
        }
        for (id, v) in [(2, 125), (1, 0)] {
            for _ in 0..2 {
                assert_eq!(attempt(a, id, false), (Some(v), None));
                assert_eq!(attempt(b, id, false), (Some(v), None));
            }
            assert!(!command(a, b, 1, 3, (id - 1) as u8));
            assert_eq!(attempt(a, id, true), (Some(v), Some((v, v + 1))));
            assert_eq!(attempt(b, id, true), (Some(v), Some((v, v + 1))));
            assert_eq!(attempt(a, id, true), (None, None));
            assert_eq!(attempt(b, id, true), (None, None));
        }
        assert!(command(a, b, 1, 3, 1));
        for op in 1..=6 {
            assert!(!command(a, b, op, 2, 1));
        }
    });
}
#[test]
fn revoked_writer() {
    pair::<1>(|a, b| {
        for (op, id, v, ok) in [
            (1, 1, 0, true),
            (6, 1, 0, true),
            (6, 1, 0, false),
            (2, 1, 80, true),
            (5, 1, 0, true),
            (1, 2, 0, false),
            (3, 1, 0, true),
            (2, 1, 1, false),
            (1, 2, 0, false),
            (4, 1, 0, true),
            (1, 2, 0, true),
            (5, 1, 0, false),
            (6, 2, 0, true),
            (3, 2, 0, true),
            (4, 2, 0, true),
            (1, 3, 0, true),
        ] {
            assert_eq!(command(a, b, op, id, v), ok);
            for key in [0, id] {
                assert_eq!(attempt(a, key, true), (None, None));
                assert_eq!(attempt(b, key, true), (None, None));
            }
        }
    });
}

// Enumerate all accepted orderings for a single ID. Replay from boot before
// each probe so that a successful consume or next begin cannot affect siblings.
fn prefix(path: &[u8], count: &mut usize) {
    *count += 1;
    for op in 2..=6 {
        pair::<1>(|a, b| {
            assert!(command(a, b, 1, 1, 0));
            for &prior in path {
                assert!(command(a, b, prior, 1, 80));
            }
            assert!(!command(a, b, 2, 1, 126));
            assert!(!command(a, b, 9, 1, 0));
            let ok = command(a, b, op, 1, 80);
            let peek = attempt(a, 1, false);
            assert_eq!(peek, attempt(b, 1, false));
            let free = command(a, b, 1, 2, 0);
            let consumed = attempt(a, 1, true);
            assert_eq!(consumed, attempt(b, 1, true));
            assert_eq!(peek.0, consumed.0);
            assert!(!(free && consumed.1.is_some()));
            assert_eq!(command(a, b, 1, 2, 0), consumed.1.is_some());
            if ok {
                assert!(!path.contains(&op));
                let mut next = path.to_vec();
                next.push(op);
                prefix(&next, count);
            }
        });
    }
}
#[test]
fn histories() {
    let mut n = 0;
    prefix(&[], &mut n);
    println!("prefixes={n}");
    assert!(n > 20);
}

#[test]
#[cfg(not(miri))]
fn exhaustion() {
    pair::<1>(|a, b| {
        for id in 1..=u16::MAX {
            for op in [1, 6, 3, 4] {
                assert!(command(a, b, op, id, 0));
            }
        }
        for id in 0..=u16::MAX {
            assert!(!command(a, b, 1, id, 0));
        }
        for op in 2..=6 {
            assert!(!command(a, b, op, u16::MAX, 0));
        }
    });
}
