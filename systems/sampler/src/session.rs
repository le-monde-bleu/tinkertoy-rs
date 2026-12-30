use super::{PAUSE, REPLY, REQUEST_STOP, RUN, STOP_TAG, TAG};
use tt_startup::{Action, Context, Policy, Trap};
#[derive(Default)]
pub(super) enum Session {
    #[default]
    Idle,
    Active(u32),
    Responded(u32),
    Stopping(u32),
}
impl Policy for Session {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        match (c.current, t) {
            (0, Trap::Service(RUN)) if matches!(self, Self::Idle) => {
                *self = Self::Active(arg);
                Action::Run(1, 0)
            }
            (0, Trap::Service(REQUEST_STOP)) if matches!(self,Self::Active(tag)|Self::Responded(tag) if *tag==arg) =>
            {
                *self = Self::Stopping(arg);
                Action::Run(1, 0)
            }
            (0, Trap::Service(REPLY)) => match *self {
                Self::Responded(tag) => Action::Run(0, tag),
                _ => Action::Run(0, u32::MAX),
            },
            (1, Trap::Service(TAG)) => match *self {
                Self::Active(tag) => Action::Run(c.current, tag),
                _ => Action::Run(c.current, u32::MAX),
            },
            (1, Trap::Service(STOP_TAG)) => match *self {
                Self::Stopping(tag) => Action::Run(1, tag),
                _ => Action::Run(1, u32::MAX),
            },
            (1, Trap::Service(PAUSE)) => {
                if matches!(self, Self::Stopping(_)) {
                    *self = Self::Idle
                } else if matches!(self,Self::Active(tag) if *tag==arg) {
                    *self = Self::Responded(arg)
                }
                Action::Run(0, 0)
            }
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}
