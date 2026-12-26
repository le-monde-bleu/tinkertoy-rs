//! Sparse FIFO levels over a fixed set of four task IDs. No heap or trait objects.
#![forbid(unsafe_code)]
use tinkertoy_rs::scheduler::{Fits, Ready};
pub struct Sparse<const L: usize> {
    active: [bool; L],
    order: [u8; 4],
    ranks: [u8; 4],
    used: usize,
    retain: bool,
}
impl<const L: usize> Sparse<L> {
    pub fn new(retain: bool) -> Self {
        assert!(L <= 4);
        Self {
            active: [false; L],
            order: [0; 4],
            ranks: [0; 4],
            used: 0,
            retain,
        }
    }
}
impl<const L: usize> Fits<4, L> for Sparse<L> {}
impl<const L: usize> Ready for Sparse<L> {
    fn push(&mut self, l: usize, id: usize, _: fn(usize, usize, usize) -> bool) {
        assert!(id < 4 && self.used < 4 && !self.order[..self.used].contains(&(id as u8)));
        self.active[l] = true;
        self.order[self.used] = id as u8;
        self.ranks[id] = l as u8;
        self.used += 1;
    }
    fn remove(&mut self, l: usize, id: usize) {
        assert_eq!(self.ranks[id] as usize, l);
        let i = self.order[..self.used]
            .iter()
            .position(|&v| v as usize == id)
            .unwrap();
        self.order.copy_within(i + 1..self.used, i);
        self.used -= 1;
        if !self.retain
            && !self.order[..self.used]
                .iter()
                .any(|&x| self.ranks[x as usize] as usize == l)
        {
            self.active[l] = false;
        }
    }
    fn top(&self) -> Option<(usize, usize)> {
        (0..L).rev().filter(|&l| self.active[l]).find_map(|l| {
            self.order[..self.used]
                .iter()
                .copied()
                .find(|&x| self.ranks[x as usize] as usize == l)
                .map(|x| (l, x as usize))
        })
    }
}
