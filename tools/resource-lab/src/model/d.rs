use super::*;
mod contract {
    use super::*;
    #[cfg(not(feature = "small"))]
    pub(super) struct Grant<'a>(&'a mut Slots, usize, u8);
    #[cfg(not(feature = "small"))]
    pub(super) fn authorize(w: &mut Slots, i: usize, op: u8, g: u8) -> Option<Grant<'_>> {
        let next = loan(w.get(i), op, g)?;
        Some(Grant(w, i, next))
    }
    #[cfg(not(feature = "small"))]
    impl Grant<'_> {
        pub(super) fn commit(self) {
            self.0.put(self.1, self.2)
        }
    }
    pub(super) struct Active<'a>(usize, &'a Slots);
    pub(super) struct Absent<'a>(usize, &'a Ready);
    pub(super) fn active(s: &Slots, i: usize, g: u8) -> Option<Active<'_>> {
        (cfg!(feature = "small") || s.get(i) == 16 + g).then_some(Active(i, s))
    }
    pub(super) fn absent(r: &Ready, i: usize) -> Option<Absent<'_>> {
        (r.get(i) == 0).then_some(Absent(i, r))
    }
    pub(super) fn schedule(r: &mut Ready, Active(i, _): Active, op: u8) -> Option<()> {
        r.put(i, ready(r.get(i), op)?);
        Some(())
    }
    #[cfg(not(feature = "small"))]
    pub(super) fn retire(s: &mut Slots, Absent(i, _): Absent, g: u8) -> Option<()> {
        s.put(i, stack(s.get(i), 3, g)?);
        Some(())
    }
}
#[derive(Default)]
pub struct System {
    queue: Ready,
    frames: Slots,
    writers: Slots,
}
impl System {
    fn route(&mut self, i: usize, op: u8, g: u8) -> Option<()> {
        use contract::*;
        match op {
            0 | 1 => schedule(&mut self.queue, active(&self.frames, i, g)?, op)?,
            #[cfg(not(feature = "small"))]
            3 => retire(&mut self.frames, absent(&self.queue, i)?, g)?,
            #[cfg(not(feature = "small"))]
            2 | 4 => self.frames.put(i, stack(self.frames.get(i), op, g)?),
            #[cfg(not(feature = "small"))]
            5..=9 => authorize(&mut self.writers, i, op, g)?.commit(),
            _ => return None,
        }
        Some(())
    }
    pub(super) fn execute(&mut self, i: usize, op: u8, g: u8) -> bool {
        self.route(i, op, g).is_some()
    }
}
