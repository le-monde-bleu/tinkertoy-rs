use tt_contracts::{identity::Ticket, request::Ring};
fn main() {
    let mut digest = 0u64;
    let mut cases = 0;
    for n in 0..7usize.pow(6) {
        let mut data = [[0]; 2];
        let mut s = tt_control::WithQueue::<2, Ring<Ticket>>::new(&mut data);
        assert!(s.command(1, 1, 0));
        assert!(s.command(1, 2, 1));
        let mut x = n;
        for _ in 0..6 {
            let op = (2 + x % 7) as u8;
            x /= 7;
            let result = match op {
                7 => s.try_consume(1, |_| Some(())).map_or(0, |r| r.0),
                8 => {
                    let mut seen = 0;
                    assert!(s
                        .try_consume::<()>(1, |v| {
                            seen = v;
                            None
                        })
                        .is_none());
                    seen
                }
                _ => s.command(op, 1, 99) as u8,
            };
            digest = digest.wrapping_mul(257).wrapping_add(result as u64);
        }
        assert!(!s.command(1, 3, 1));
        for op in [2, 5, 3, 4] {
            assert!(s.command(op, 2, 42))
        }
        assert!(!s.command(1, 3, 1));
        assert!(s.try_consume::<()>(2, |_| None).is_none());
        assert_eq!(s.try_consume(2, |_| Some(())), Some((42, ())));
        assert!(s.command(1, 3, 1));
        assert!(!s.command(6, 2, 0));
        digest = digest
            .wrapping_mul(257)
            .wrapping_add(s.command(1, 4, 0) as u64);
        cases += 1;
    }
    let mut data = [[0]; 2];
    let mut s = tt_control::WithQueue::<2, Ring<Ticket>>::new(&mut data);
    for id in 1..=65535 {
        for op in [1, 6, 3, 4] {
            assert!(s.command(op, id, 0))
        }
    }
    assert!(!s.command(1, 0, 0) && !s.command(1, 1, 0));
    println!("{cases},{digest},65535");
}
