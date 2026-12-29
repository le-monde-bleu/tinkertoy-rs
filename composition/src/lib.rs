//! Static service bindings. Machine policy and boot stay in the system.
#![no_std]
#![forbid(unsafe_code)]

pub mod dispatch;

use core::marker::PhantomData;
use tt_modules::services::{Call, Service};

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
            assert!(entries[i].id >= 16, "reserved service");
            let mut j = 0;
            while j < i {
                assert!(entries[j].id != entries[i].id, "duplicate service");
                j += 1;
            }
            i += 1;
        }
        Self(entries)
    }

    const fn find(&self, id: u8) -> Option<&Binding<H>> {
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

/// Only the system supplies the transport. R carries no runtime state.
pub struct Client<R, F, H = Scalar>(F, PhantomData<(R, H)>);

impl<H: 'static, R: Recipe<H>, F: FnMut(u8, u32) -> u32> Client<R, F, H> {
    pub fn new(send: F) -> Self {
        Self(send, PhantomData)
    }
}

impl<H: 'static, R: Recipe<H>, F: FnMut(u8, u32) -> u32, const ID: u8> Call<ID>
    for Client<R, F, H>
{
    fn call(&mut self, value: u32) -> u32 {
        const { assert!(R::TABLE.find(ID).is_some(), "missing required service") };
        (self.0)(ID, value)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tt_modules::services::Loopback;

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
