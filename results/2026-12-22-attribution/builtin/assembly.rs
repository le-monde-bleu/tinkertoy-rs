type Input=Inbox<tinkertoy_rs::events::Registry<3>,tinkertoy_rs::request::Shift<Job>,Slots>;
type Control=Dynamic<tinkertoy_rs::scheduler::Multi<2,4,true>>;
#[cfg(not(target_os="none"))]const QUEUE:usize=2;
#[cfg(not(target_os="none"))]const POOL:usize=2;
