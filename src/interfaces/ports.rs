#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Id(pub u8);
impl Id {
    /// Static service slots, never truncate a raw syscall argument.
    pub fn service(n: u32) -> Option<Self> {
        match n {
            1 => Some(Self(1)),
            2 => Some(Self(2)),
            3 => Some(Self(3)),
            _ => None,
        }
    }
}
/// Staging storage only. The transfer channel privately owns its device buffer.
/// Each successful put reserves a distinct slot until exactly one take.
pub trait Pool: Default {
    fn put(&mut self, sample: u8) -> Option<usize>;
    fn take(&mut self, index: usize) -> Option<u8>;
}

#[derive(Debug, PartialEq, Eq)]
pub enum StageError {
    Refused,
    Corrupt,
}
pub trait Sampler: Default {
    /// Stateful downstream transforms may retain their original semantics.
    /// Refused promises no application-side commit.
    fn checked(
        &mut self,
        store: &mut impl Pool,
        client: u8,
        id: u16,
        value: u8,
    ) -> Result<u8, StageError> {
        Ok(self.sample(store, client, id, value))
    }
    /// Runs on the consumer's stack after dequeue. Only the data byte is mutable.
    fn sample(&mut self, store: &mut impl Pool, client: u8, id: u16, value: u8) -> u8;
}

/// Slot zero is idle. Default must be empty, busy includes suspended
/// and queued IDs. A sibling reuses the completed frame's parent.
pub mod modules {
    use super::Id;
    /// Rejection must leave both the active stack and waiting order unchanged.
    pub trait Scheduler<const N: usize>: Default {
        fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id>;
        fn complete(&mut self) -> Option<(usize, Option<Id>)>;
        fn busy(&self, id: Id) -> bool;
    }
}
