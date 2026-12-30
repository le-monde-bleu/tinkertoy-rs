//! Optional bridge between the machine ABI and typed service keys.
pub mod workers;
use tt_modules::{
    dispatcher::{Routine, Table, FIRST_SERVICE},
    execution::Error,
};
use tt_startup::{Action, Context, Handler, Policy, Trap};

/// Keep machine context separate from the untrusted service argument.
pub trait Routes {
    type Key: TryFrom<u8>;
    fn service(&mut self, ctx: Context, op: Self::Key, value: u32) -> Action;
    fn receive(&mut self, ctx: Context) -> Action {
        Action::Run(ctx.current, u32::MAX)
    }
    /// A tick subscriber gets the interrupted slot, never a UART reader.
    fn tick(&mut self, current: usize) -> Action {
        Action::Run(current, u32::MAX)
    }
}

/// Opt in through Startup::State. A custom Policy needs no adapter.
pub struct Routed<T>(pub T);
impl<T: Routes> Policy for Routed<T> {
    #[inline(always)]
    fn handle(&mut self, ctx: Context, trap: Trap, value: u32) -> Action {
        match trap {
            Trap::Tick => self.0.tick(ctx.current),
            Trap::Receive => self.0.receive(ctx),
            Trap::Service(id) => {
                if id >= FIRST_SERVICE {
                    if let Ok(op) = T::Key::try_from(id) {
                        return self.0.service(ctx, op, value);
                    }
                }
                Action::Run(ctx.current, u32::MAX)
            }
        }
    }
}

/// A queued event resumes the interrupted task; only immediate delivery enters a handler.
pub fn activation(current: usize, result: Result<Option<Handler>, Error>) -> Action {
    match result {
        Ok(Some(f)) => Action::Enter(f),
        Ok(None) => Action::Run(current, 0),
        Err(_) => Action::Run(current, u32::MAX),
    }
}

/// Drain on RX or a successful admission, never on a denied call or a data word.
/// Only zero-valued success for a recipe-selected service may trigger the poll.
#[inline(always)]
pub fn dispatch_rx<C: 'static>(
    state: &mut C,
    table: &Table<Routine<C>>,
    ctx: Context,
    trap: Trap,
    value: u32,
    admitted: impl FnOnce(u8) -> bool,
    drain: impl FnOnce(&mut C, &mut dyn FnMut() -> Option<u8>) -> usize,
) -> Action {
    match trap {
        Trap::Service(id) => {
            let d = table.dispatch_to(state, ctx.current, id, value);
            if d.result != 0 || !admitted(id) {
                return Action::Run(d.next, d.result);
            }
        }
        Trap::Receive => {}
        _ => return Action::Run(ctx.current, u32::MAX),
    }
    Action::Run(drain(state, ctx.read), 0)
}

/// The departing frame may be reused for one sibling. Poll only when none was queued.
#[inline(always)]
pub fn finish_event(
    done: Result<Option<Handler>, Error>,
    poll: impl FnOnce() -> Option<Handler>,
) -> Action {
    match done {
        Ok(next) => Action::Return(next.or_else(poll)),
        Err(_) => Action::Run(0, u32::MAX),
    }
}
