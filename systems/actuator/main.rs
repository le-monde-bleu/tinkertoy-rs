#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
const COUNT: usize = 1;
const ROLE: u8 = 1;
#[cfg(not(feature = "compact"))]
type Schedule = tt_execution::runtime::Valve;
#[cfg(feature = "compact")]
type Schedule = tt_compact::Scan<tt_compact::Arrival, false>;
#[cfg(feature = "compact")]
type Control = tt_compact::Counted<Schedule, tt_compact::Slots<4>>;
#[cfg(not(feature = "compact"))]
type Control = tt_execution::composition::Managed<Schedule, tt_event::events::Registry<4>>;
#[cfg(feature = "compact")]
type Dispatch = tt_compact::Eager;
#[cfg(not(feature = "compact"))]
type Dispatch = tt_execution::composition::Direct;
#[cfg(all(target_arch = "arm", feature = "compact"))]
type StackHeap<'a> = tt_compact::Bitmap<'a, 1024>;
#[cfg(all(target_arch = "arm", not(feature = "compact")))]
type StackHeap<'a> = tt_memory::heap::Heap<'a, tt_memory::memory::Constant<8>>;
#[cfg(target_arch = "x86")]
const IRQ_MASK: Option<(bool, bool)> = Some((false, true));

#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../common/pc/mod.rs"]
mod pc_image;
