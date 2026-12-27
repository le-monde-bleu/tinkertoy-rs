use super::*;
#[derive(Default)]
struct QueueManager(Ready);
#[derive(Default)]
struct FrameManager(Slots);
#[derive(Default)]
struct LoanManager(Slots);
impl QueueManager {
    fn pending(&self, i: usize) -> bool {
        self.0.get(i) != 0
    }
    fn apply(&mut self, i: usize, op: u8) -> Option<()> {
        self.0.put(i, ready(self.0.get(i), op)?);
        Some(())
    }
}
impl FrameManager {
    fn active(&self, i: usize, g: u8) -> bool {
        self.0.get(i) == 16 + g
    }
    #[cfg(not(feature = "small"))]
    fn apply(&mut self, i: usize, op: u8, g: u8) -> Option<()> {
        self.0.put(i, stack(self.0.get(i), op, g)?);
        Some(())
    }
}
#[cfg(not(feature = "small"))]
impl LoanManager {
    fn apply(&mut self, i: usize, op: u8, g: u8) -> Option<()> {
        self.0.put(i, loan(self.0.get(i), op, g)?);
        Some(())
    }
}
#[derive(Default)]
pub struct System {
    queue: QueueManager,
    frames: FrameManager,
    writers: LoanManager,
}
impl System {
    pub(super) fn execute(&mut self, i: usize, op: u8, g: u8) -> bool {
        match op {
            0 | 1 if cfg!(feature = "small") || self.frames.active(i, g) => self.queue.apply(i, op),
            #[cfg(not(feature = "small"))]
            2..=4 if op != 3 || !self.queue.pending(i) => self.frames.apply(i, op, g),
            #[cfg(not(feature = "small"))]
            5..=9 => self.writers.apply(i, op, g),
            _ => None,
        }
        .is_some()
    }
}
