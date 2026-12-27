use super::*;
#[derive(Default)]
struct Scheduler(Ready);
#[derive(Default)]
struct Controller(Slots);
#[derive(Default)]
struct Device(Slots);
#[derive(Default)]
pub struct System {
    scheduler: Scheduler,
    task: Controller,
    device: Device,
}
impl Scheduler {
    fn event(&mut self, i: usize, op: u8, task: &Controller, g: u8) -> bool {
        if !cfg!(feature = "small") && task.0.get(i) != 16 + g {
            return false;
        }
        let Some(n) = ready(self.0.get(i), op) else {
            return false;
        };
        self.0.put(i, n);
        true
    }
}
#[cfg(not(feature = "small"))]
impl Controller {
    fn event(&mut self, i: usize, op: u8, g: u8, q: &Scheduler) -> bool {
        if op == 3 && q.0.get(i) != 0 {
            return false;
        }
        let Some(n) = stack(self.0.get(i), op, g) else {
            return false;
        };
        self.0.put(i, n);
        true
    }
}
#[cfg(not(feature = "small"))]
impl Device {
    fn event(&mut self, i: usize, op: u8, g: u8) -> bool {
        let Some(n) = loan(self.0.get(i), op, g) else {
            return false;
        };
        self.0.put(i, n);
        true
    }
}
impl System {
    pub(super) fn execute(&mut self, i: usize, op: u8, g: u8) -> bool {
        match op {
            0 | 1 => self.scheduler.event(i, op, &self.task, g),
            #[cfg(not(feature = "small"))]
            2..=4 => self.task.event(i, op, g, &self.scheduler),
            #[cfg(not(feature = "small"))]
            _ => self.device.event(i, op, g),
            #[cfg(feature = "small")]
            _ => false,
        }
    }
}
