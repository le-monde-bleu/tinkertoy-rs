//! Build a ranked logical task service from a factory, initialization and
//! scheduler admission. Machine frames and physical stacks are not involved.
use crate::{
    scheduler::assembly::{create_ranked, Create, Handle, Kill},
    task::{CreateError, Error, Finalize, Init, Lifecycle, Priority, Retirable, Status},
};

/// On failure, the owned record drops before publication. Handle<Create>
/// must preserve the queue on Err. Return the scheduler choice separately
/// from the new record index (neither is a machine resume address).
pub fn create<T: Status + Priority, E>(
    tasks: &mut impl Lifecycle<T>,
    scheduler: &mut impl Handle<Create>,
    build: impl FnOnce(usize) -> Result<T, E>,
    init: impl Init<T, E>,
) -> Result<(usize, Option<usize>), CreateError<E>> {
    let mut next = None;
    let id = tasks.create(
        |slot| init.init(build(slot)?),
        |slot, task| {
            let Ok(choice) = create_ranked(scheduler, slot, task) else {
                return false;
            };
            next = choice;
            true
        },
    )?;
    Ok((id, next))
}

/// Kill must withdraw the task before finalization and reject a running task.
/// Only for logical tasks with no other outstanding owners.
pub fn remove<T: Retirable>(
    tasks: &mut impl Lifecycle<T>,
    scheduler: &mut impl Handle<Kill>,
    slot: usize,
    finish: impl Finalize<T>,
) -> Result<Option<usize>, Error> {
    let mut next = None;
    tasks.retire(
        slot,
        |id, _| {
            let Ok(choice) = scheduler.send(Kill(id)) else {
                return false;
            };
            next = choice;
            true
        },
        finish,
    )?;
    Ok(next)
}
