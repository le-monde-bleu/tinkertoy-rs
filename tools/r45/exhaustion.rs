// Private fixture. Jump directly to the penultimate serial without changing start().
#[test]
fn last_serial() {
    let ch = Channel::<1>::new();
    ch.seq.set(u32::MAX - 1);
    let req = ch.start().unwrap();
    let notice = req.notice();
    assert!(notice.byte(41));
    assert!(req.retire().is_ok());
    assert!(ch.start().is_none());
    assert!(!notice.byte(42) && !notice.stopped());
    assert!(ch.seq.get() == u32::MAX);
}
