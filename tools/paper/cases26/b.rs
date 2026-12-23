#![no_std]
use core::marker::PhantomData;
extern "C" {
    fn dispatch26(ids: *mut u16, flags: *mut u8, buf: *mut u8, op: u8, id: u16, v: u8) -> i32;
}
pub struct WithQueue<'a, const N: usize, Q> {
    ids: [u16; 3],
    flags: [u8; 2],
    data: &'a mut [[u8; 1]; N],
    marker: PhantomData<Q>,
}
impl<'a, const N: usize, Q> WithQueue<'a, N, Q> {
    pub fn new(data: &'a mut [[u8; 1]; N]) -> Self {
        assert!(N == 2);
        Self {
            ids: [0; 3],
            flags: [0; 2],
            data,
            marker: PhantomData,
        }
    }
    fn call(&mut self, op: u8, id: u16, v: u8) -> i32 {
        // SAFETY: three disjoint live arrays of 3 words, 2 bytes and 2 bytes.
        // The synchronous function checks indices and retains no pointer.
        unsafe {
            dispatch26(
                self.ids.as_mut_ptr(),
                self.flags.as_mut_ptr(),
                self.data.as_mut_ptr().cast(),
                op,
                id,
                v,
            )
        }
    }
    pub fn command(&mut self, op: u8, id: u16, v: u8) -> bool {
        op <= 6 && self.call(op, id, v) >= 0
    }
    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        let v = u8::try_from(self.call(7, id, 0)).ok()?;
        let t = stage(v)?;
        assert!(self.call(8, id, 0) == 0);
        Some((v, t))
    }
}
