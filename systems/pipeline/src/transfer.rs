use tt_stages::Jobs;
use tt_startup::{Action, Context, Policy, Trap};
#[derive(Default)]
pub(super) struct Fifo([Option<u8>; 2]);
impl Jobs for Fifo {
    fn push(&mut self, v: u8) -> bool {
        let Some(slot) = self.0.iter_mut().find(|v| v.is_none()) else {
            return false;
        };
        *slot = Some(v);
        true
    }
    fn pop(&mut self) -> Option<u8> {
        let first = self.0[0].take();
        self.0[0] = self.0[1].take();
        first
    }
}
#[derive(Default)]
pub(super) struct Transfer(u8);
impl Policy for Transfer {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        match (c.current, t) {
            (0, Trap::Service(16)) => Action::Run(1, 0),
            (1, Trap::Service(17)) if arg <= 125 => {
                self.0 = arg as u8;
                Action::Run(0, 0)
            }
            (0, Trap::Service(18)) => Action::Run(0, self.0.into()),
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}
