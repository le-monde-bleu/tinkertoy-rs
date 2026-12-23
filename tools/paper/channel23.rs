#![no_std]
#![forbid(unsafe_code)]

#[test]
fn late_write() {
    use tt_contracts::transfer::{Channel, Tagged};
    let mut x = [0];
    let mut a = Channel::<Tagged>::new(&mut x).unwrap();
    let mut l = a.submit().unwrap();
    assert!(a.cancel());
    l.bytes()[0] = 99;
    assert!(a.submit().is_err());
    assert!(a.poll().is_none());
    assert!(a.give_back(l.stop()).is_ok());
    let mut next = a.submit().unwrap();
    assert_eq!(next.bytes(), &[0]);
    next.bytes()[0] = 42;
    a.advance_device();
    assert!(a.give_back(next.stop()).is_ok());
    assert_eq!(a.poll(), Some([42]));
}
