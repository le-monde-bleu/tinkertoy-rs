#![no_std]
#![no_main]
#[allow(dead_code)]
mod machine;
use machine::*;
#[path = "../shared/lifecycle.rs"]
mod app;
#[cfg(feature = "alloc")]
#[path = "../shared/arena.rs"]
mod arena;
