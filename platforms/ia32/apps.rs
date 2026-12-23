//! Independent multiboot images. Only one role is linked into each ELF.
#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
#![no_main]
#[cfg(lifecycle)]
#[path = "app_lifecycle.rs"]
mod app;
#[cfg(gateway)]
#[path = "app_gateway.rs"]
mod app;
#[cfg(any(monitor, actuator, thermal))]
#[path = "app_events.rs"]
mod app;
#[cfg(pipeline)]
#[path = "app_pipeline.rs"]
mod app;
#[cfg(dynamic)]
#[path = "../shared/arena.rs"]
mod arena;
#[cfg(any(sampler, pipeline))]
include!(env!("ASSEMBLY"));
#[cfg(sampler)]
#[path = "app_sampler.rs"]
mod app;
#[cfg(edge)]
#[path = "app_edge.rs"]
mod app;
mod machine;
#[cfg(dynamic)]
mod policies;

// Expose operations, never the raw port selector or IDT setup.
use machine::*;
#[cfg(lifecycle)]
use tinkertoy_rs::task::X86Frame;
#[cfg(not(lifecycle))]
use tinkertoy_rs::wire::*;
