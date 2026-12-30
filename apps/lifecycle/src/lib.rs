#![no_std]
#![forbid(unsafe_code)]
pub const CYCLES: u8 = 6;
pub fn worker(value: u8) -> u8 {
    value.wrapping_add(1)
}

pub fn run(mut cycle: impl FnMut(u32) -> u32) -> u32 {
    let mut last = 0;
    for i in 1..=u32::from(CYCLES) {
        last = cycle(i);
        #[cfg(feature = "acceptance")]
        assert!(last == i);
    }
    last
}
