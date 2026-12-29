//! Application side. Only the system binary knows about the machine.
#![no_std]
#![forbid(unsafe_code)]

use tt_modules::{services::invoke, syscall::Call};

pub fn check(port: &mut impl Call<16>, value: u32) -> u32 {
    port.call(value)
}

pub fn run(byte: u8) -> Option<u8> {
    invoke(&[byte], &mut [0], |input, out| {
        *out.first_mut()? = input[0];
        Some(1)
    })?
    .first()
    .copied()
}

#[test]
fn different_providers_share_one_checked_boundary() {
    assert_eq!(run(42), Some(42));
    assert_eq!(invoke(&[42], &mut [0], |_, _| Some(2)), None);
}

/// Same nonblocking sample conversion in both execution models.
pub fn sample(raw: u16) -> u32 {
    u32::from(raw) * 3300 / 4095
}
