//! Static event registration with idle reserved at zero.
//! Changing the binding of a running event affects its next invocation.
pub use tt_interfaces::modules::RegisterError;
use tt_interfaces::Id;
pub struct Registry<const N: usize> {
    entries: [usize; N],
}
impl<const N: usize> Registry<N> {
    pub fn new(entries: [usize; N]) -> Self {
        const {
            assert!(N > 0 && N <= 256);
        }
        assert!(entries[0] != 0);
        Self { entries }
    }
    pub fn lookup(&self, id: Id) -> Option<usize> {
        self.entries.get(id.0 as usize).copied().filter(|v| *v != 0)
    }
    pub fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        if id.0 == 0 || entry == 0 {
            return Err(RegisterError::Invalid);
        }
        *self
            .entries
            .get_mut(id.0 as usize)
            .ok_or(RegisterError::Invalid)? = entry;
        Ok(())
    }
    pub fn unregister(
        &mut self,
        id: Id,
        busy: impl FnOnce(Id) -> bool,
    ) -> Result<(), RegisterError> {
        if id.0 == 0 {
            return Err(RegisterError::Invalid);
        }
        if self.lookup(id).is_none() {
            return Err(RegisterError::Missing);
        }
        if busy(id) {
            return Err(RegisterError::Busy);
        }
        self.entries[id.0 as usize] = 0;
        Ok(())
    }
}

impl<const N: usize> tt_interfaces::modules::Table<N> for Registry<N> {
    fn new(entries: [usize; N]) -> Self {
        Self::new(entries)
    }
    fn lookup(&self, id: Id) -> Option<usize> {
        self.lookup(id)
    }
    fn register(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.register(id, entry)
    }
    fn unregister(&mut self, id: Id, busy: impl FnOnce(Id) -> bool) -> Result<(), RegisterError> {
        self.unregister(id, busy)
    }
}
