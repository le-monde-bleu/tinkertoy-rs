#![no_std]
#![forbid(unsafe_code)]
pub const CYCLES: u8 = 6;
pub fn worker(value: u8) -> u8 {
    value.wrapping_add(1)
}
