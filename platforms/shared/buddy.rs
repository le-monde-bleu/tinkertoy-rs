//! Preserve owned blocks across the pointer-only arena ABI.
#![forbid(unsafe_code)]
use tinkertoy_rs::memory::{Block, Book, Buddy};

pub(super) struct Index {
    tree: Buddy<32>,
    live: [Option<Block>; 20],
}
impl Index {
    pub(super) const fn new(bytes: usize) -> Self {
        assert!(bytes == 1024);
        Self {
            tree: Buddy::new(8, 128),
            live: [const { None }; 20],
        }
    }
    pub(super) fn take(&mut self, size: usize) -> Option<(usize, usize)> {
        let slot = self.live.iter_mut().find(|s| s.is_none())?;
        let b = self.tree.take(size)?;
        let extent = (b.offset(), b.size());
        *slot = Some(b);
        Some(extent)
    }
    pub(super) fn release_offset(&mut self, offset: usize) -> Option<usize> {
        let slot = self
            .live
            .iter_mut()
            .find(|s| s.as_ref().is_some_and(|b| b.offset() == offset))?;
        let b = slot.take()?;
        let bytes = b.size();
        self.tree.put(b).expect("live buddy block");
        Some(bytes)
    }
}
