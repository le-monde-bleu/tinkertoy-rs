#![forbid(unsafe_code)]
use tinkertoy_rs::{
    grant::{with_pool, Candidate, Ledger, Placement, View},
    placement::{BitmapFit, BuddyFit, FirstFit, Fixed},
};

struct Offer<const S: usize, const L: usize>;
impl<const S: usize, const L: usize> Placement for Offer<S, L> {
    fn suggest(_: View<'_>, _: usize) -> Option<Candidate> {
        Some(Candidate {
            start: S,
            length: L,
        })
    }
}
fn state<const N: usize>(b: &Ledger<N>) -> Vec<Candidate> {
    b.view().occupied().collect()
}
#[test]
fn untrusted_proposals_are_atomic() {
    let mut b = Ledger::<3>::new(32);
    b.reserve::<Offer<8, 16>>(12, 4).unwrap();
    let before = state(&b);
    macro_rules! bad {
        ($s:expr,$l:expr) => {{
            assert_eq!(b.reserve::<Offer<{ $s }, { $l }>>(8, 8), None);
            assert_eq!(state(&b), before);
        }};
    }
    bad!(0, 0);
    bad!(1, 8);
    bad!(8, 16);
    bad!(0, 16);
    bad!(16, 16);
    bad!(24, 16);
    bad!(0, 32);
    bad!(0, 7);
    bad!(usize::MAX - 7, 8);
    bad!(8, usize::MAX);
    assert!(b.reserve::<Offer<0, 8>>(9, 2).is_none());
    for (n, a) in [(0, 1), (1, 0), (3, 3), (1, 16), (usize::MAX, 8)] {
        assert!(b.reserve::<FirstFit>(n, a).is_none())
    }
    for i in [9, 16, 24, usize::MAX] {
        assert!(b.remove(i).is_none())
    }
    assert_eq!(state(&b), before);
    assert_eq!(b.reserve::<Offer<24, 8>>(1, 1).unwrap().start, 24);
    assert_eq!(b.reserve::<FirstFit>(8, 8).unwrap().start, 0);
    assert_eq!(b.remove(8), Some(16));
    assert_eq!(b.remove(8), None);
}
#[repr(align(8))]
struct Storage([u8; 64]);
#[test]
fn borrowed_ranges_and_leaks() {
    let mut s = Storage([0; 64]);
    assert!(with_pool::<3, _>(&mut s.0[1..33], |_| ()).is_none());
    with_pool::<3, _>(&mut s.0, |mut pool| {
        let a = pool.allocate::<Fixed<16>>(9, 8).unwrap();
        pool.bytes(&a).fill(7);
        let b = pool.allocate::<BuddyFit>(9, 4).unwrap();
        pool.bytes(&b).fill(9);
        assert_eq!(pool.bytes(&a), [7; 16]);
        // Explicitly exercise a client losing its release capability.
        #[allow(clippy::forget_non_drop)]
        core::mem::forget(a);
        assert!(pool.allocate::<Offer<0, 8>>(8, 8).is_none());
        pool.release(b);
        let c = pool.allocate::<BitmapFit>(48, 8).unwrap();
        pool.bytes(&c).fill(11);
        assert!(pool.allocate::<FirstFit>(1, 1).is_none());
        pool.release(c);
    })
    .unwrap();
    assert_eq!(s.0[..16], [7; 16]);
    assert_eq!(s.0[16..], [11; 48]);
}
#[test]
fn compact_book_and_capacity() {
    let mut b = Ledger::<20>::new(1024);
    assert_eq!(core::mem::size_of_val(&b), 84);
    for i in 0..20 {
        let c = b.reserve::<BuddyFit>(9, 8).unwrap();
        assert_eq!(c.start, i * 16)
    }
    assert_eq!(b.reserve::<FirstFit>(1, 1), None);
    for i in (0..20).rev() {
        assert_eq!(b.remove(i * 16), Some(16))
    }
    assert_eq!(b.reserve::<BitmapFit>(1024, 8).unwrap().length, 1024);
    assert_eq!(b.remove(0), Some(1024));
    assert_eq!(b.reserve::<BuddyFit>(1024, 8).unwrap().start, 0);
}
// Independent byte-owner array. Free by exact start, not by interval search.
fn enumerate<P: Placement>(kind: u8) {
    let depth = if cfg!(miri) { 2 } else { 5 };
    for mut word in 0..9usize.pow(depth) {
        let mut b = Ledger::<3>::new(32);
        let mut bytes = [0u8; 32];
        for _ in 0..depth {
            let op = word % 9;
            word /= 9;
            if op < 5 {
                let n = [1usize, 9, 17, 32, 33][op];
                let l = match kind {
                    1 => n.max(8).next_power_of_two(),
                    2 if n <= 16 => 16,
                    2 => 64,
                    _ => n.div_ceil(8) * 8,
                };
                let step = if kind == 0 { 8 } else { l };
                let count = (0..32).filter(|&i| bytes[i] == i as u8 + 1).count();
                let expected = (0..32)
                    .step_by(step)
                    .find(|&i| count < 3 && i + l <= 32 && bytes[i..i + l].iter().all(|&v| v == 0))
                    .map(|start| Candidate { start, length: l });
                assert_eq!(b.reserve::<P>(n, 8), expected);
                if let Some(c) = expected {
                    bytes[c.start..c.start + l].fill(c.start as u8 + 1)
                }
            } else {
                let i = (op - 5) * 8;
                let size = bytes.iter().filter(|&&v| v == i as u8 + 1).count();
                assert_eq!(b.remove(i), (size > 0).then_some(size));
                bytes[i..i + size].fill(0);
            }
            let mut actual = [0u8; 32];
            for c in b.view().occupied() {
                let span = &mut actual[c.start..c.start + c.length];
                assert!(span.iter().all(|&x| x == 0));
                span.fill(c.start as u8 + 1)
            }
            assert_eq!(actual, bytes);
        }
    }
}
#[test]
fn first_fit_model() {
    enumerate::<FirstFit>(0)
}
#[test]
fn bitmap_model() {
    enumerate::<BitmapFit>(0)
}
#[test]
fn buddy_model() {
    enumerate::<BuddyFit>(1)
}
#[test]
fn fixed_model() {
    enumerate::<Fixed<16>>(2)
}
