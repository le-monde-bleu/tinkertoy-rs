//! Application-facing interfaces. No board dependencies.
#![no_std]
#![forbid(unsafe_code)]

pub mod execution;
pub mod memory;
pub mod scheduler;
pub mod services;
pub mod task;
