#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::Pool;

/// The consumer sees one committed measurement, never a device loan.
pub fn stage(pool: &mut impl Pool, sample: u8) -> Option<(usize, bool)> {
    if sample > 125 {
        return None;
    }
    Some((pool.put(sample)?, sample >= 80))
}
