#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::grant;
#[path = "../../src/storage/placement.rs"]
mod placement;
pub use placement::*;
