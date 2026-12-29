//! Static service bindings. Machine policy and boot stay in the system.
#![no_std]
#![forbid(unsafe_code)]

pub mod dispatch;

use core::marker::PhantomData;
use tt_modules::services::{Call, Service};

/// Numbers below this boundary belong to the machine ABI.
pub const FIRST_SERVICE: u8 = 16;

/// Direct dispatch has no table. One declaration fixes the wire numbers
/// and gives the receiver a closed key for exhaustive matching.
#[macro_export]
macro_rules! service_ids {
    ($vis:vis enum $name:ident { $($op:ident = $id:literal),+ $(,)? }) => {
        #[repr(u8)]
        $vis enum $name { $($op = $id),+ }
        const _: () = { $(::core::assert!($name::$op as u8 >= $crate::FIRST_SERVICE, "reserved service");)+ };
        impl ::core::convert::TryFrom<u8> for $name {
            type Error = ();
            fn try_from(id: u8) -> ::core::result::Result<Self, ()> {
                use ::core::result::Result::{Ok, Err};
                match id { $($id => Ok(Self::$op),)+ _ => Err(()) }
            }
        }
    };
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
        // Force const validation even when the transport never sends a call.
        const {
            let _ = R::TABLE;
        }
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
