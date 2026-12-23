type Input=Inbox<tinkertoy_rs::events::Registry<3>,tinkertoy_rs::request::Shift<tinkertoy_rs::modules::Job>,tinkertoy_rs::modules::Slots>;
type Control=tinkertoy_rs::modules::Dynamic<tinkertoy_rs::scheduler::Multi<2,4,true>>;
#[cfg(not(target_os="none"))]const QUEUE:usize=2;
#[cfg(not(target_os="none"))]const POOL:usize=2;
