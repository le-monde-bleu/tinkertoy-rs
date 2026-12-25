//! The five R36 Pipeline selections, independent of the target.
#![forbid(unsafe_code)]

type Registry = table::Sparse;
type Jobs = fifo::Circular<tinkertoy_rs::modules::Job, 2>;
type Buffers = pool::Bitmap<2>;
type Control = fixed::Fixed<scan::Scan>;

pub(super) fn pipeline() -> u8 {
    application::run::<Registry, Jobs, Buffers, Control>()
}
