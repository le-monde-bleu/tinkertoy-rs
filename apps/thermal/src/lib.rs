#![no_std]
#![forbid(unsafe_code)]

/// Whole degrees Celsius from a unipolar probe.
pub fn sample(kind: u16, value: u32) -> Option<u32> {
    (kind == 40 && value <= 125).then_some(value)
}

pub fn overheated(value: u32) -> bool {
    value >= 80
}

#[test]
fn boundaries() {
    assert_eq!(sample(40, 0), Some(0));
    assert_eq!(sample(40, 125), Some(125));
    assert_eq!(sample(40, 126), None);
    assert_eq!(sample(41, 80), None);
    assert!(!overheated(79));
    assert!(overheated(80));
}

#[inline]
pub fn report(key: u32, v: u8, raise: impl FnOnce(u32) -> u32) -> (bool, Option<u32>) {
    if !overheated(sample(40, v.into()).unwrap()) {
        return (false, None);
    }
    assert!(key != 0);
    let receipt = raise(key);
    assert!(receipt == key);
    (true, Some(receipt))
}
pub fn run(mut raise: impl FnMut(u32) -> u32, mut log: impl FnMut(&[u8])) {
    if report(1, 79, &mut raise).0 {
        log(b"THERMAL 79 RESUMED\n");
    } else {
        log(b"THERMAL 79 NORMAL\n");
    }
    if report(2, 80, raise).0 {
        log(b"THERMAL 80 RESUMED\n");
    } else {
        log(b"THERMAL 80 NORMAL\n");
    }
}
