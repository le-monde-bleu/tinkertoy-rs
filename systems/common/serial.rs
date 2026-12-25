//! Common image entry for the two serialized UART roles.
#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
mod assembly;
mod wire;
use assembly::{assemble, Assemble};
use wire::{Compatible, Image, Peer, Wire};

#[cfg(sampler)]
type Link = wire::Link;
#[cfg(sampler)]
type Storage = wire::Storage;
type System = Image<Wire, Peer>;

#[cfg(target_arch = "arm")]
#[path = "../../platforms/arm/board/mod.rs"]
#[allow(dead_code)]
mod board;
#[cfg(target_arch = "arm")]
const ROLE: u8 = 0;
#[cfg(all(target_arch = "arm", edge))]
use board::edge::{run as entry, State};
#[cfg(all(target_arch = "arm", sampler))]
use board::interaction::{consumer as entry, State};

#[cfg(target_arch = "arm")]
fn init() -> (State, usize) {
    assemble::<System>()
}
#[cfg(target_arch = "arm")]
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}

#[cfg(target_arch = "x86")]
#[path = "../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;
#[cfg(target_arch = "x86")]
use tinkertoy_rs::wire::message;
#[cfg(target_arch = "x86")]
#[cfg_attr(edge, path = "../../platforms/ia32/app_edge.rs")]
#[cfg_attr(sampler, path = "../../platforms/ia32/app_sampler.rs")]
mod port;
#[cfg(target_arch = "x86")]
use port::State;

// The IA-32 machine calls app::State::new. Delegate to the unchanged
// application port only after checking the same peer bound as ARM.
#[cfg(target_arch = "x86")]
mod app {
    #![forbid(unsafe_code)]
    pub struct State(super::State);
    impl State {
        pub fn new() -> (Self, usize) {
            let (state, sp) = super::assemble::<super::System>();
            (Self(state), sp)
        }
    }
    impl core::ops::Deref for State {
        type Target = super::State;
        fn deref(&self) -> &Self::Target {
            &self.0
        }
    }
    impl core::ops::DerefMut for State {
        fn deref_mut(&mut self) -> &mut Self::Target {
            &mut self.0
        }
    }
}

impl<P: Compatible<W>, W> Assemble for Image<W, P> {
    type Product = (State, usize);
    fn assemble() -> Self::Product {
        #[cfg(target_arch = "arm")]
        {
            (
                State::default(),
                board::frame(board::bottom() + 1024, entry as usize),
            )
        }
        #[cfg(target_arch = "x86")]
        {
            State::new()
        }
    }
}
