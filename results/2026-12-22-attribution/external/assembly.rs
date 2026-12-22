type Input=Inbox<table::Sparse,fifo::Circular<Job,2>,pool::Bitmap<2>>;
type Control=fixed::Fixed<scan::Scan>;
#[cfg(not(target_os="none"))]const QUEUE:usize=2;
#[cfg(not(target_os="none"))]const POOL:usize=2;
