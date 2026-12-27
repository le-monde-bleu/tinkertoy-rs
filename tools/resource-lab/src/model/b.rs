use super::*;
// One manager owns the complete registry and all admission decisions.
#[derive(Default)]
pub struct System {
    registry: Manager,
}
#[derive(Default)]
struct Manager {
    queue: Ready,
    frames: Slots,
    writers: Slots,
}
impl System {
    pub(super) fn execute(&mut self, i: usize, op: u8, g: u8) -> bool {
        self.registry.apply(i, op, g).is_some()
    }
}
impl Manager {
    fn apply(&mut self, i: usize, op: u8, g: u8) -> Option<()> {
        let s = self.frames.get(i);
        let r = self.queue.get(i);
        match op {
            0 | 1 if cfg!(feature = "small") || s == 16 + g => self.queue.put(i, ready(r, op)?),
            #[cfg(not(feature = "small"))]
            2..=4 if op != 3 || r == 0 => self.frames.put(i, stack(s, op, g)?),
            #[cfg(not(feature = "small"))]
            5..=9 => self.writers.put(i, loan(self.writers.get(i), op, g)?),
            _ => return None,
        }
        Some(())
    }
}
