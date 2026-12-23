type Input=Inbox<table::Sparse,fifo::Circular<tinkertoy_rs::modules::Job,2>,pool::Bitmap<2>>;
type Control=fixed::Fixed<scan::Scan>;
#[cfg(not(target_os="none"))]const QUEUE:usize=2;
#[cfg(not(target_os="none"))]const POOL:usize=2;
