#![no_std]
#![forbid(unsafe_code)]
// Compile-only diagnostic. No entry point and never linked into a board image.
#[inline(never)]
pub fn large(value: u8) -> u8 {
    let data = core::hint::black_box([value; 8192]);
    core::hint::black_box(&data)[0]
}
