//! Closed protocol / peer pairs. The marker describes a trusted peer,
//! never evidence that the device has actually stopped writing.
#![forbid(unsafe_code)]
#![allow(dead_code)]
use tinkertoy_rs::transfer::{Draining, OneShot, Tagged};
pub(crate) struct Image<W, P>(core::marker::PhantomData<(W, P)>);
pub trait Compatible<W> {}
pub struct CleanSession;
pub struct SingleTerminal;
pub struct OrderedBarrier;
impl Compatible<Tagged> for CleanSession {}
impl Compatible<OneShot> for SingleTerminal {}
impl Compatible<Draining> for OrderedBarrier {}

#[cfg(all(feature = "single-peer", feature = "drain-peer"))]
compile_error!("conflicting peer declarations");
#[cfg(all(feature = "one-shot", feature = "draining"))]
compile_error!("conflicting protocol declarations");
#[cfg(all(
    any(feature = "one-shot", feature = "draining"),
    not(any(feature = "single-peer", feature = "drain-peer"))
))]
compile_error!("untagged protocol requires a peer declaration");

#[cfg(feature = "single-peer")]
pub type Peer = SingleTerminal;
#[cfg(all(not(feature = "single-peer"), feature = "drain-peer"))]
pub type Peer = OrderedBarrier;
#[cfg(not(any(feature = "single-peer", feature = "drain-peer")))]
pub type Peer = CleanSession;

#[cfg(feature = "one-shot")]
pub type Wire = OneShot;
#[cfg(all(not(feature = "one-shot"), feature = "draining"))]
pub type Wire = Draining;
#[cfg(not(any(feature = "one-shot", feature = "draining")))]
pub type Wire = Tagged;

#[cfg(sampler)]
pub use sample::*;
#[cfg(sampler)]
mod sample {
    #[cfg(feature = "external")]
    pub use backend::Storage;
    use tinkertoy_rs::interaction::{Endpoint, Message};
    #[cfg(not(feature = "external"))]
    pub use tinkertoy_rs::modules::Slots as Storage;
    #[cfg(not(feature = "shift"))]
    use tinkertoy_rs::request::Ring as Queue;
    #[cfg(feature = "shift")]
    use tinkertoy_rs::request::Shift as Queue;
    const SHARED: bool = !cfg!(feature = "private");
    const BUFFERS: usize = if cfg!(feature = "one-buffer") { 1 } else { 2 };
    pub type Link = Endpoint<super::Wire, Queue<Message>, SHARED, BUFFERS>;
}
