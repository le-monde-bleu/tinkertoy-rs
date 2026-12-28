//! Default uses Sparse, Circular, Bitmap and Fixed<Scan>. The first five
//! switches select dependency-free alternatives without changing the port.
#![forbid(unsafe_code)]
use tinkertoy_rs::modules::Job;

#[cfg(not(feature = "dense"))]
type Registry = table::Sparse;
#[cfg(feature = "dense")]
type Registry = tinkertoy_rs::events::Registry<3>;
#[cfg(not(feature = "shift"))]
type Jobs = fifo::Circular<Job, 2>;
#[cfg(feature = "shift")]
type Jobs = tinkertoy_rs::request::Shift<Job>;
#[cfg(not(feature = "slots"))]
type Buffers = pool::Bitmap<2>;
#[cfg(feature = "slots")]
type Buffers = tinkertoy_rs::modules::Slots;
#[cfg(not(feature = "multi"))]
type Policy = scan::Scan;
#[cfg(feature = "multi")]
type Policy = tinkertoy_rs::scheduler::Multi<2, 4, true>;
#[cfg(not(feature = "dynamic"))]
type Control = fixed::Fixed<Policy>;
#[cfg(feature = "dynamic")]
type Control = tinkertoy_rs::modules::Dynamic<Policy>;
#[cfg(feature = "inline-stage")]
type Stage = tinkertoy_rs::modules::InlineStage;
#[cfg(not(feature = "inline-stage"))]
type Stage = tinkertoy_rs::modules::ChannelStage;
pub type System = crate::jobs::Pipeline<Registry, Jobs, Buffers, Control, Stage>;
