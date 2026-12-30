//! Sparse occupied entries. Keep event IDs independent of physical order.
use tt_modules::execution::{Bindings, Error, Handler};
pub struct Sparse<const N: usize>([Option<(usize, Handler)>; N]);
impl<const N: usize> Sparse<N> {
    pub fn new(entries: [Option<Handler>; N]) -> Self {
        let mut s = Self([None; N]);
        for (i, entry) in entries.into_iter().enumerate() {
            if entry.is_some() {
                s.bind(i, entry).unwrap();
            }
        }
        s
    }
}
impl<const N: usize> Bindings for Sparse<N> {
    fn lookup(&self, id: usize) -> Option<Handler> {
        self.0.iter().flatten().find(|v| v.0 == id).map(|v| v.1)
    }
    fn bind(&mut self, id: usize, h: Option<Handler>) -> Result<(), Error> {
        if id == 0 || id >= N {
            return Err(Error::Invalid);
        }
        let index = self.0.iter().position(|x| x.is_some_and(|v| v.0 == id));
        let pos = match (index, h) {
            (Some(i), _) => i,
            (None, None) => return Err(Error::Missing),
            (None, Some(_)) => self.0.iter().position(Option::is_none).ok_or(Error::Full)?,
        };
        self.0[pos] = h.map(|f| (id, f));
        Ok(())
    }
}
