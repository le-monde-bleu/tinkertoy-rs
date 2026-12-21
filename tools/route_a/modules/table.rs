#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{events::RegisterError, modules::Bindings, runtime::Id};
pub struct Sparse([Option<(Id, usize)>; 2]);
impl Bindings for Sparse {
    fn empty() -> Self {
        Self([None; 2])
    }
    fn get(&self, id: Id) -> Option<usize> {
        self.0.iter().flatten().find(|x| x.0 == id).map(|x| x.1)
    }
    fn bind(&mut self, id: Id, e: usize) -> Result<(), RegisterError> {
        if !(1..=2).contains(&id.0) || e == 0 {
            return Err(RegisterError::Invalid);
        }
        let at = self
            .0
            .iter()
            .position(|v| v.is_some_and(|x| x.0 == id))
            .or_else(|| self.0.iter().position(Option::is_none))
            .ok_or(RegisterError::Busy)?;
        self.0[at] = Some((id, e));
        Ok(())
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        if id.0 == 0 {
            return Err(RegisterError::Invalid);
        }
        let at = self
            .0
            .iter()
            .position(|v| v.is_some_and(|x| x.0 == id))
            .ok_or(RegisterError::Missing)?;
        self.0[at] = None;
        Ok(())
    }
}
