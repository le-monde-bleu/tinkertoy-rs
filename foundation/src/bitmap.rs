/// Bit positions outside the logical length are always zero.
pub struct BitVector<const WORDS: usize> {
    words: [u32; WORDS],
    count: usize,
}
impl<const W: usize> BitVector<W> {
    pub fn new(count: usize, ones: bool) -> Self {
        assert!(count.div_ceil(32) <= W);
        Self {
            count,
            words: core::array::from_fn(|i| {
                let bits = count.saturating_sub(i * 32).min(32);
                if ones {
                    u32::MAX.checked_shr((32 - bits) as u32).unwrap_or(0)
                } else {
                    0
                }
            }),
        }
    }
    pub fn contains(&self, i: usize) -> bool {
        i < self.count && self.words[i / 32] & (1 << (i % 32)) != 0
    }
    pub fn set(&mut self, i: usize, value: bool) -> bool {
        if i >= self.count {
            return false;
        }
        let m = 1 << (i % 32);
        if value {
            self.words[i / 32] |= m
        } else {
            self.words[i / 32] &= !m
        }
        true
    }
    pub fn indices(
        &self,
        range: core::ops::RangeInclusive<usize>,
    ) -> impl DoubleEndedIterator<Item = usize> + '_ {
        let end = (*range.end()).min(self.count.saturating_sub(1));
        (*range.start()..=end).filter(|&i| self.contains(i))
    }
    pub fn first(&self) -> Option<usize> {
        let (i, w) = self.words.iter().enumerate().find(|(_, w)| **w != 0)?;
        Some(i * 32 + w.trailing_zeros() as usize)
    }
}
