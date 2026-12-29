#![forbid(unsafe_code)]
use tt_modules::services::FrameReceiver;

#[test]
fn split_reject_then_resume_without_overreading() {
    for cut in 0..=3 {
        let mut rx = FrameReceiver::<3>::default();
        let mut bytes = [0, 1, 2, 3, 4, 5, 6].into_iter();
        let decode = |f: &[u8; 3]| (f[0] != 0).then_some(*f);
        let mut first = bytes.by_ref().take(cut);
        assert_eq!(rx.receive(|| first.next(), decode), None);
        assert_eq!(rx.receive(|| bytes.next(), decode), Some([3, 4, 5]));
        assert_eq!(bytes.next(), Some(6));
    }
}

#[test]
fn independent_receivers_and_single_byte_frames() {
    let mut a = FrameReceiver::<2>::default();
    let mut b = FrameReceiver::<1>::default();
    let mut bytes = [7].into_iter();
    assert_eq!(a.receive(|| bytes.next(), |f| Some(*f)), None);
    assert_eq!(b.receive(|| Some(42), |f| Some(f[0])), Some(42));
    assert_eq!(a.receive(|| Some(9), |f| Some(*f)), Some([7, 9]));
}
