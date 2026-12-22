#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
const COUNT: usize = 1;
const ROLE: u8 = 15;
type Control = tt_execution::composition::Managed<tt_urgent::Urgent, tt_event::events::Registry<4>>;
type Dispatch = tt_execution::composition::Direct;
#[cfg(target_arch = "arm")]
type StackHeap<'a> = tt_memory::heap::Heap<'a, tt_memory::memory::Constant<8>>;
#[cfg(target_arch = "x86")]
const IRQ_MASK: Option<(bool, bool)> = Some((false, true));

#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../common/pc/mod.rs"]
mod pc_image;
