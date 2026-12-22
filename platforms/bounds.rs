//! A saved frame must fit in one stack, including when slots have metadata gaps.
#[inline(always)]
pub const fn fits(sp: usize, low: usize, size: usize, frame: usize, alignment: usize) -> bool {
    alignment.is_power_of_two()
        && sp & (alignment - 1) == 0
        && size >= frame
        && sp >= low
        && sp - low <= size - frame
        && low.checked_add(size).is_some()
}
