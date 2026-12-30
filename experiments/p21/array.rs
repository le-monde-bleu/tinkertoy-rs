//! Small, contiguous one-level ready or wait queue (test provider).
use tt_modules::scheduler::{Fits, Ready};
#[derive(Clone, Copy)]
pub struct Array<const N: usize> {
    ids: [usize; N],
    len: usize,
}
impl<const N: usize> Default for Array<N> {
    fn default() -> Self {
        Self {
            ids: [0; N],
            len: 0,
        }
    }
}
impl<const N: usize> Fits<N, 1> for Array<N> {}
impl<const N: usize> Ready for Array<N> {
    fn push(&mut self, level: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        assert_eq!(level, 0);
        let i = self.ids[..self.len]
            .iter()
            .position(|&old| before(level, id, old))
            .unwrap_or(self.len);
        self.ids.copy_within(i..self.len, i + 1);
        self.ids[i] = id;
        self.len += 1;
    }
    fn top(&self) -> Option<(usize, usize)> {
        self.ids[..self.len].first().map(|&id| (0, id))
    }
    fn remove(&mut self, _: usize, id: usize) {
        let i = self.ids[..self.len].iter().position(|&x| x == id).unwrap();
        self.ids.copy_within(i + 1..self.len, i);
        self.len -= 1;
    }
}
