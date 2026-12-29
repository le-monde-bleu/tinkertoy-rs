//! Add one owned property to a record without copying its capabilities.
//! Nest With for more fields. The outer field is released first on rollback.
use super::{Finalize, Identifier, MutableLevel, Priority, State, Status};

pub struct With<P, X> {
    pub extra: X,
    pub base: P,
}
impl<P: Identifier, X> Identifier for With<P, X> {
    fn id(&self) -> usize {
        self.base.id()
    }
}
impl<P: Priority, X> Priority for With<P, X> {
    fn priority(&self) -> u8 {
        self.base.priority()
    }
}
impl<P: MutableLevel, X> MutableLevel for With<P, X> {
    fn set_level(&mut self, p: u8) -> bool {
        self.base.set_level(p)
    }
}
impl<P: Status, X> Status for With<P, X> {
    fn state(&self) -> State {
        self.base.state()
    }
    fn set_state(&mut self, s: State) {
        self.base.set_state(s)
    }
}
impl<P, X, A: Finalize<X>, B: Finalize<P>> Finalize<With<P, X>> for (A, B) {
    fn finish(self, value: With<P, X>) {
        self.0.finish(value.extra);
        self.1.finish(value.base);
    }
}
