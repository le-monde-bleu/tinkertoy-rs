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
