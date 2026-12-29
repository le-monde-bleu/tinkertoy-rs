//! N30 mapper and common actions over an already decoded scalar request.
use super::{Binding, Table};
use tt_modules::services::{Decision, Request};

pub type Routine<C> = fn(&mut C, Request) -> Decision;
impl<C> Binding<Routine<C>> {
    pub const fn route(id: u8, handle: Routine<C>) -> Self {
        Self { id, handle }
    }
}

/// Direct match, table lookup or a downstream mapping. No machine frame access.
pub trait Mapper<C, Id = u8> {
    fn route(&self, id: Id) -> Option<Routine<C>>;
}
impl<C: 'static> Mapper<C> for Table<Routine<C>> {
    fn route(&self, id: u8) -> Option<Routine<C>> {
        self.find(id).map(|e| e.handle)
    }
}
impl<C, Id, F: Fn(Id) -> Option<Routine<C>>> Mapper<C, Id> for F {
    fn route(&self, id: Id) -> Option<Routine<C>> {
        self(id)
    }
}

/// Observe the proposed decision, never a mutable resume address.
pub trait Injector {
    fn before(&mut self, _: Request) {}
    fn after(&mut self, _: Request, _: Decision) {}
}
impl Injector for () {}
/// Decode only application numbers. Hooks and routines still see the original ABI request.
pub fn dispatch_with<C, Id: TryFrom<u8>>(
    mapper: &impl Mapper<C, Id>,
    state: &mut C,
    r: Request,
    hooks: &mut impl Injector,
) -> Decision {
    hooks.before(r);
    let decision = match r.id {
        0..super::FIRST_SERVICE => r.deny(),
        id => Id::try_from(id)
            .ok()
            .and_then(|key| mapper.route(key))
            .map_or_else(|| r.deny(), |run| run(state, r)),
    };
    hooks.after(r, decision);
    decision
}
