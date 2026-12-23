#![forbid(unsafe_code)]
use tt_control::Sessions;

#[test]
fn exhaustion_and_session_reset() {
    let mut buffers = [[0u8; 1]; 1];
    let mut s = Sessions::new(&mut buffers);
    for id in 1..=u16::MAX {
        assert!(s.command(1, id, 0));
        assert!(s.command(6, id, 0));
        assert!(s.command(3, id, 0));
        assert!(s.command(4, id, 0));
        assert_eq!(s.take(id), None);
    }
    assert!(!s.command(1, 0, 0));
    assert!(!s.command(1, 1, 0));
    drop(s);
    let mut fresh = Sessions::new(&mut buffers);
    assert!(fresh.command(1, 1, 0));
}

#[test]
fn two_live_loans_and_cancellation() {
    let mut buffers = [[0u8; 1]; 2];
    let mut s = Sessions::new(&mut buffers);
    assert!(s.command(1, 1, 0));
    assert!(s.command(1, 2, 1));
    assert!(s.command(2, 2, 79));
    assert!(s.command(5, 2, 0));
    assert!(s.command(6, 1, 0));
    assert!(s.command(2, 1, 125));
    assert!(!s.command(2, 2, 42));
    assert!(s.command(3, 2, 0));
    assert!(s.command(4, 2, 0));
    assert!(!s.command(1, 3, 1));
    assert_eq!(s.take(2), Some(79));
    assert_eq!(s.take(2), None);
    assert!(s.command(3, 1, 0));
    assert!(!s.command(1, 3, 0));
    assert!(s.command(4, 1, 0));
    assert!(s.command(1, 3, 0));
    assert!(!s.command(5, 1, 0));
    assert_eq!(s.take(1), None);
}

#[test]
fn terminal_order_and_cancel_before_commit() {
    for order in [[2, 3, 4, 5], [2, 3, 5, 4], [2, 5, 3, 4]] {
        for at in 0..=4 {
            let mut buffers = [[0u8; 1]; 1];
            let mut s = Sessions::new(&mut buffers);
            assert!(s.command(1, 1, 0));
            for (i, op) in order.into_iter().enumerate() {
                if i == at {
                    assert!(s.command(6, 1, 0));
                }
                let accepted = s.command(op, 1, 80);
                if op != 5 || at == 4 {
                    assert!(accepted);
                }
            }
            assert!(!s.command(6, 1, 0));
            assert_eq!(s.take(1), (at == 4).then_some(80));
            assert!(s.command(1, 2, 0));
        }
    }
}
