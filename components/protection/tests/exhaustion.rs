#![forbid(unsafe_code)]
use tt_protection::Delivery;

#[test]
fn serial_never_wraps() {
    let mut buffers = [[0]; 2];
    let mut flow = Delivery::<true>::new(&mut buffers).unwrap();
    for serial in 1..=u16::MAX {
        let r = flow.issue(0).unwrap();
        assert_eq!(r.serial(), serial);
        assert!(flow.write(r, 29) && flow.notice(r) && flow.stop(r) && flow.give(r));
        let result = flow.commit(r, Some).unwrap();
        if serial == u16::MAX {
            assert!(flow.issue(1).is_none());
            assert_eq!(flow.pending(), Some(result));
        }
        assert!(flow.ack(result));
    }
    assert!(flow.issue(0).is_none() && flow.issue(1).is_none());
}
