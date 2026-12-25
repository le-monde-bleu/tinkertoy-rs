// N10 control for the same protection, specialized to the two-slot workload.
#[derive(Default)]
struct Hand {
    queue: Storage,
    rank: [Option<u8>; 2],
}
impl Fits<2, 4> for Hand {}
#[cold]
#[inline(never)]
fn bad_order() -> ! {
    panic!("not ready")
}
impl Ready for Hand {
    fn push(&mut self, level: usize, id: usize, cmp: fn(usize, usize, usize) -> bool) {
        if self.rank[id].is_some() {
            bad_order()
        }
        self.queue.push(level, id, cmp);
        self.rank[id] = Some(level as u8);
    }
    fn remove(&mut self, level: usize, id: usize) {
        if self.rank[id] != Some(level as u8) {
            bad_order()
        }
        self.queue.remove(level, id);
        self.rank[id] = None;
    }
    fn top(&self) -> Option<(usize, usize)> {
        match self.queue.top() {
            Some((_, id)) => match self.rank.get(id) {
                Some(Some(level)) => Some((*level as usize, id)),
                _ => bad_order(),
            },
            None if self.rank[0].is_none() && self.rank[1].is_none() => None,
            None => bad_order(),
        }
    }
}
