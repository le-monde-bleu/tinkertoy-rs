//! Local resources have no external writer or notification queue.
/// The returned value cannot borrow the scratch value through the callback.
pub fn inline<T, R>(mut value: T, stage: impl FnOnce(&mut T) -> R) -> R {
    stage(&mut value)
}

/// One private pending value. Keys are local to this session and never wrap.
/// Give replaceable code the scoped view only, not the owner.
pub struct ClosedSession<T> {
    key: u32,
    pending: Option<T>,
}
impl<T> Default for ClosedSession<T> {
    fn default() -> Self {
        Self {
            key: 0,
            pending: None,
        }
    }
}
impl<T> ClosedSession<T> {
    pub fn begin(&mut self, value: T) -> Result<u32, T> {
        if self.pending.is_some() || self.key == u32::MAX {
            return Err(value);
        }
        self.key += 1;
        self.pending = Some(value);
        Ok(self.key)
    }
    pub fn busy(&self) -> bool {
        self.pending.is_some()
    }
    /// A refusal must have no irreversible side effects. Keep the same key on retry.
    pub fn try_commit<R>(&mut self, key: u32, accept: impl FnOnce(&T) -> Option<R>) -> Option<R> {
        if self.key != key {
            return None;
        }
        let result = accept(self.pending.as_ref()?)?;
        self.pending = None;
        Some(result)
    }
}
