//! Generic scalar and stateful dispatch. Recipes choose handlers, never frames.

/// Numbers below this boundary belong to the machine ABI.
pub use crate::syscall::FIRST_SERVICE;

/// Synchronous scalar provider for the current machine ABI.
pub trait Service {
    fn handle(value: u32) -> u32;
}

/// The system supplies caller from Context, never from the service payload.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Request {
    pub caller: usize,
    pub id: u8,
    pub value: u32,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Decision {
    pub next: usize,
    pub result: u32,
}
impl Request {
    pub fn deny(self) -> Decision {
        self.resume(self.caller, u32::MAX)
    }
    pub fn resume(self, next: usize, result: u32) -> Decision {
        Decision { next, result }
    }
}

pub type Scalar = fn(u32) -> u32;
pub struct Binding<H = Scalar> {
    id: u8,
    handle: H,
}

impl Binding {
    pub const fn new<S: Service>(id: u8) -> Self {
        Self {
            id,
            handle: S::handle,
        }
    }
}

pub struct Table<H: 'static = Scalar>(&'static [Binding<H>]);

impl<H: 'static> Table<H> {
    /// N30's reserved-number and uniqueness rules, evaluated in Recipe::TABLE.
    pub const fn new(entries: &'static [Binding<H>]) -> Self {
        let mut i = 0;
        while i < entries.len() {
            assert!(entries[i].id >= FIRST_SERVICE, "reserved service");
            let mut j = 0;
            while j < i {
                assert!(entries[j].id != entries[i].id, "duplicate service");
                j += 1;
            }
            i += 1;
        }
        Self(entries)
    }

    pub(crate) const fn find(&self, id: u8) -> Option<&Binding<H>> {
        let mut i = 0;
        while i < self.0.len() {
            if self.0[i].id == id {
                return Some(&self.0[i]);
            }
            i += 1;
        }
        None
    }
}
impl Table {
    /// An incoming trap is dynamic, even when every application call is known.
    pub fn dispatch(&self, id: u8, value: u32) -> Option<u32> {
        self.find(id).map(|entry| (entry.handle)(value))
    }
}

pub trait Recipe<H: 'static = Scalar> {
    const TABLE: Table<H>;
}

// The checked table remains the single source of service IDs.
impl<H: 'static, R: Recipe<H>> crate::syscall::Catalog<H> for R {
    const IDS: [bool; 256] = {
        let entries = R::TABLE.0;
        let mut ids = [false; 256];
        let mut i = 0;
        while i < entries.len() {
            ids[entries[i].id as usize] = true;
            i += 1;
        }
        ids
    };
}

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

impl<C: 'static> Table<Routine<C>> {
    /// Common case without hooks. Caller comes from the machine context.
    pub fn dispatch_to(&self, state: &mut C, caller: usize, id: u8, value: u32) -> Decision {
        dispatch_with(self, state, Request { caller, id, value }, &mut ())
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
        0..FIRST_SERVICE => r.deny(),
        id => Id::try_from(id)
            .ok()
            .and_then(|key| mapper.route(key))
            .map_or_else(|| r.deny(), |run| run(state, r)),
    };
    hooks.after(r, decision);
    decision
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::services::Loopback;

    #[test]
    fn rejects_unknown_numbers_without_reserving_a_result_value() {
        const TABLE: Table =
            Table::new(&[Binding::new::<Loopback>(16), Binding::new::<Loopback>(255)]);
        assert_eq!(TABLE.dispatch(15, 1), None);
        assert_eq!(TABLE.dispatch(17, 1), None);
        assert_eq!(TABLE.dispatch(16, 0), Some(0));
        assert_eq!(TABLE.dispatch(255, u32::MAX), Some(u32::MAX));
    }
}
