#![no_std]
#![forbid(unsafe_code)]
pub const SAMPLES: [u8; 2] = [17, 25];
pub fn stage(sample: &mut u8) -> u8 {
    *sample
}
