#![forbid(unsafe_code)]
use tinkertoy_rs::modules::Job;
pub type System = crate::jobs::Pipeline<
    table::Sparse,
    external_queue::Pair<Job>,
    pool::Bitmap<2>,
    fixed::Fixed<scan::Scan>,
>;
