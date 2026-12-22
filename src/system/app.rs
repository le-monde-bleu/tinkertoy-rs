//! Public, statically dispatched application entry points for the LM3S811 board.
//! Applications receive typed operations. No callback supplies an address or stack.
pub use crate::{
    modules::Pool,
    wire::{translate, Watch},
};

pub trait SensorPort {
    fn level(&self) -> u32;
    fn post(&mut self, watch: Watch);
    fn report(&mut self, watch: Watch) -> bool;
    fn watch(&mut self, watch: Watch);
}
pub trait Monitor {
    fn read(port: &mut impl SensorPort, watch: Watch);
    fn notify(port: &mut impl SensorPort, watch: Watch);
}

pub trait ValvePort {
    fn water(&self) -> u32;
    fn set(&mut self, open: bool) -> bool;
    fn alert(&mut self);
    fn acknowledge(&mut self);
    fn empty(&mut self);
}
pub trait Actuator {
    fn open(port: &mut impl ValvePort);
    fn close(port: &mut impl ValvePort);
    fn alert(port: &mut impl ValvePort);
}

pub trait Gateway {
    /// Return the initialized prefix length. Invalid lengths are discarded.
    fn handle(input: &[u8; 32], output: &mut [u8; 64]) -> Option<usize>;
}

pub trait Sampler: Default {
    /// Runs on the consumer's stack after dequeue. Only the data byte is mutable.
    fn sample(&mut self, store: &mut impl Pool, client: u8, id: u16, value: u8) -> u8;
}
