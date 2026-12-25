//! Native single-flight sampler binding. Not a replacement for a shared UART.
#![no_std]
#![forbid(unsafe_code)]
#[path = "../../../systems/common/assembly.rs"]
pub mod assembly;
use tinkertoy_rs::{
    identity::Ticket,
    request::{Device, Packet, Queue, RequestDomain, Ring, Shift, Tagged},
};
pub type Reading = Packet<Ticket>;
pub struct SingleFlight<Q>(core::marker::PhantomData<Q>);
pub type Circular = SingleFlight<Ring<Reading>>;
pub type Shifting = SingleFlight<Shift<Reading>>;
impl<Q: Queue<Reading>> assembly::Assemble for SingleFlight<Q> {
    type Product = RequestDomain<Tagged, Q, Device<Reading>>;
    fn assemble() -> Self::Product {
        RequestDomain::default()
    }
}
