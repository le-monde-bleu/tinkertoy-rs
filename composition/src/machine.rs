//! Optional bridge between the machine ABI and typed service keys.
pub mod workers;
use tt_modules::{dispatcher::FIRST_SERVICE, execution::Error};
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
