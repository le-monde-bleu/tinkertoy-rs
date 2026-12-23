//! Independent boundary assertions for all three Edge implementations.
#![forbid(unsafe_code)]
use tt_contracts::request::Ring;
use tt_control::WithQueue;
type Key = u16;

#[test]
fn cancel_late_write_and_retry() {
    let mut data = [[0u8; 1]; 2];
    let mut s = WithQueue::<2, Ring<Key>>::new(&mut data);
    assert!(s.command(1, 1, 0) && s.command(6, 1, 0));
    assert!(!s.command(1, 2, 0));
    assert!(s.command(2, 1, 78) && s.command(3, 1, 0));
    assert!(!s.command(1, 2, 0));
    assert!(s.command(4, 1, 0) && s.command(1, 2, 0));
    assert!(!s.command(5, 1, 0));
    assert!(!s.command(4, 1, 0));
    assert!(s.command(2, 2, 79) && s.command(5, 2, 0));
    assert_eq!(s.try_consume(2, Some), None);
    assert!(s.command(3, 2, 0) && s.command(4, 2, 0));
    assert_eq!(
        s.try_consume(2, |v| {
            assert_eq!(v, 79);
            None::<u8>
        }),
        None
    );
    assert!(!s.command(1, 3, 0));
    assert_eq!(s.try_consume(2, Some), Some((79, 79)));
    assert_eq!(s.try_consume(2, Some), None);
    assert!(s.command(1, 3, 0));
}

#[test]
fn interleaved_clients() {
    for order in [[2, 3, 4, 5], [2, 3, 5, 4], [2, 5, 3, 4]] {
        let mut data = [[0u8; 1]; 2];
        let mut s = WithQueue::<2, Ring<Key>>::new(&mut data);
        assert!(s.command(1, 1, 0) && s.command(1, 2, 1));
        for op in order {
            assert!(s.command(op, 2, 81));
            assert!(s.command(op, 1, 78));
        }
        assert_eq!(s.try_consume(1, Some), Some((78, 78)));
        assert!(s.command(1, 3, 0));
        assert!(!s.command(5, 1, 0));
        assert_eq!(s.try_consume(2, Some), Some((81, 81)));
    }
}
