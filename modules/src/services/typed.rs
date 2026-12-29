//! Decode and run a selected operation. Successful replies fit below u32::MAX.
use super::{Decision, Request};
pub use crate::syscall::{Invoke, Operation};

/// Adapt one already selected operation. The dispatcher checks the number,
/// this adapter checks the payload. The machine still validates the next slot.
pub fn serve<C, O: Operation>(
    state: &mut C,
    caller: usize,
    value: u32,
    run: impl FnOnce(&mut C, usize, O) -> Option<(usize, O::Reply)>,
) -> Decision {
    let r = Request {
        caller,
        id: O::ID,
        value,
    };
    match O::decode(value).and_then(|args| run(state, caller, args)) {
        Some((next, value)) => r.resume(next, u32::from(value.into())),
        None => r.deny(),
    }
}
