//! Application side. Only the system binary knows about the machine.
#![no_std]
#![forbid(unsafe_code)]

use tt_modules::services::{invoke, Call, Process};

pub fn check(port: &mut impl Call<16>, value: u32) -> u32 {
    port.call(value)
}

struct Echo;

impl Process<1, 1> for Echo {
    fn handle(input: &[u8; 1], output: &mut [u8; 1]) -> Option<usize> {
        output.copy_from_slice(input);
        Some(1)
    }
}

pub fn run(byte: u8) -> Option<u8> {
    invoke::<1, 1, Echo>(&[byte], &mut [0])?.first().copied()
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Oversized;
    impl Process<1, 1> for Oversized {
        fn handle(_: &[u8; 1], _: &mut [u8; 1]) -> Option<usize> {
            Some(2)
        }
    }

    #[test]
    fn different_providers_share_one_checked_boundary() {
        assert_eq!(run(42), Some(42));
        assert_eq!(invoke::<1, 1, Oversized>(&[42], &mut [0]), None);
    }
}

/// Same nonblocking sample conversion in both execution models.
pub fn sample(raw: u16) -> u32 {
    u32::from(raw) * 3300 / 4095
}
