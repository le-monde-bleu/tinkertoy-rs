use super::*;
use tt_execution::composition::{Controller, Direct, Dispatcher, Id, Managed};
use tt_scheduler::kernel::Highest;
type Policy = tt_execution::runtime::Events<Highest, Mode>;
#[cfg(feature = "preempt")]
type Mode = tt_scheduler::kernel::Preempt;
#[cfg(not(feature = "preempt"))]
type Mode = tt_scheduler::kernel::Cooperative;
pub struct Engine(Managed<Policy, tt_event::events::Registry<4>>);
impl Engine {
    pub fn start(tops: [usize; 1]) -> (Self, usize) {
        (
            Self(Managed::new(entries())),
            board::frame(tops[0], driver as usize),
        )
    }
    pub fn step(&mut self, sp: usize, code: u8, a: usize, f: &mut Frame) -> usize {
        match code {
            1 => {
                let entry = Direct::post(&mut self.0, Id(a as u8), sp).unwrap();
                f.reply(0);
                entry.map_or(sp, |e| board::frame(sp, e))
            }
            2 => {
                let (parent, sibling) = self.0.complete().unwrap();
                parent | sibling.map_or(0, |k| k.0 as usize)
            }
            9 => {
                assert!(!(1..=3).any(|i| self.0.busy(Id(i))));
                f.reply(0);
                sp
            }
            _ => sp,
        }
    }
}
// Sibling installation must happen after dispatch releases the current frame.
pub(super) fn sibling(s: &State, plan: usize) -> usize {
    board::frame(plan & !7, Direct::resume(&s.engine.0, Id((plan & 7) as u8)))
}
