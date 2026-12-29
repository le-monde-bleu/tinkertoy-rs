//! Application-side calls over a system-supplied transport. No trap or frame access.
pub const FIRST_SERVICE: u8 = 16;

/// Compile-time service membership. H distinguishes wire signatures.
/// Implementations must derive membership from the selected routes.
pub trait Catalog<H> {
    const IDS: [bool; 256];
}
use core::marker::PhantomData;

/// An application asks for just the operations it uses.
pub trait Call<const ID: u8> {
    fn call(&mut self, value: u32) -> u32;
}

/// The provider owns validation. Encoders and decoders must agree on the
/// word layout. Data crossing the trap is always treated as untrusted.
pub trait Operation: Sized {
    const ID: u8;
    type Reply: Into<u16> + TryFrom<u16>;
    fn encode(self) -> u32;
    fn decode(word: u32) -> Option<Self>;
}

/// Applications need no knowledge of the system recipe or its transport.
pub trait Invoke<O: Operation> {
    fn request(&mut self, op: O) -> Option<O::Reply>;
}

/// Only the system supplies the transport. R carries no runtime state.
pub struct Client<R, F, H = fn(u32) -> u32>(F, PhantomData<(R, H)>);

impl<H, R: Catalog<H>, F: FnMut(u8, u32) -> u32> Client<R, F, H> {
    pub fn new(send: F) -> Self {
        // Force const validation even when the transport never sends a call.
        const {
            let _ = R::IDS;
        }
        Self(send, PhantomData)
    }
}

impl<H, R: Catalog<H>, F: FnMut(u8, u32) -> u32, const ID: u8> Call<ID> for Client<R, F, H> {
    fn call(&mut self, value: u32) -> u32 {
        const {
            assert!(
                ID >= FIRST_SERVICE && R::IDS[ID as usize],
                "missing required service"
            )
        };
        (self.0)(ID, value)
    }
}

/// Implemented by the system from the same entries as the dispatch table.
pub trait Provides<H, O: Operation> {}

impl<H, O: Operation, R: Catalog<H> + Provides<H, O>, F: FnMut(u8, u32) -> u32> Invoke<O>
    for Client<R, F, H>
{
    fn request(&mut self, op: O) -> Option<O::Reply> {
        const {
            assert!(
                O::ID >= FIRST_SERVICE && R::IDS[O::ID as usize],
                "missing typed service"
            )
        }
        let word = (self.0)(O::ID, op.encode());
        O::Reply::try_from(u16::try_from(word).ok()?).ok()
    }
}
