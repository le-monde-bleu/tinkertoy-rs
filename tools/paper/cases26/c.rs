#![no_std]
#![forbid(unsafe_code)]
mod memory;
use core::marker::PhantomData;
use memory::BitVector;
const WRITE: usize = 0;
const STOP: usize = 1;
const RETURN: usize = 2;
const NOTICE: usize = 3;
const CANCEL: usize = 4;
pub struct WithQueue<'a, const N: usize, Q> {
    ids: [u16; N],
    flags: [BitVector<1>; N],
    data: &'a mut [[u8; 1]; N],
    last: u16,
    marker: PhantomData<Q>,
}
impl<'a, const N: usize, Q> WithQueue<'a, N, Q> {
    pub fn new(data: &'a mut [[u8; 1]; N]) -> Self {
        Self {
            ids: [0; N],
            flags: core::array::from_fn(|_| BitVector::new(5, false)),
            data,
            last: 0,
            marker: PhantomData,
        }
    }
    pub fn command(&mut self, op: u8, id: u16, v: u8) -> bool {
        if id == 0 {
            return false;
        }
        if op == 1 {
            let i = v as usize;
            if self.last.checked_add(1) != Some(id) || self.ids.get(i) != Some(&0) {
                return false;
            }
            self.ids[i] = id;
            self.flags[i] = BitVector::new(5, false);
            self.last = id;
            return true;
        }
        let Some(i) = self.ids.iter().position(|x| *x == id) else {
            return false;
        };
        let f = &mut self.flags[i];
        if f.contains(RETURN) && f.contains(NOTICE) {
            return false;
        }
        match op {
            2 if !f.contains(WRITE) && !f.contains(STOP) && v <= 125 => {
                self.data[i][0] = v;
                f.set(WRITE, true);
            }
            3 if !f.contains(STOP) && (f.contains(WRITE) || f.contains(CANCEL)) => {
                f.set(STOP, true);
            }
            4 if f.contains(STOP) && !f.contains(RETURN) => {
                f.set(RETURN, true);
            }
            5 if f.contains(WRITE) && !f.contains(NOTICE) => {
                f.set(NOTICE, true);
            }
            6 if !f.contains(CANCEL) => {
                f.set(CANCEL, true);
            }
            _ => return false,
        }
        if f.contains(CANCEL) && f.contains(RETURN) {
            self.ids[i] = 0;
        }
        true
    }
    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        if id == 0 {
            return None;
        }
        let i = self.ids.iter().position(|x| *x == id)?;
        let f = &self.flags[i];
        if !f.contains(RETURN) || !f.contains(NOTICE) {
            return None;
        }
        let v = self.data[i][0];
        let t = stage(v)?;
        self.ids[i] = 0;
        Some((v, t))
    }
}
