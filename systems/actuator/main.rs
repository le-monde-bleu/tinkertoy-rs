#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
const COUNT: usize = 1;
const ROLE: u8 = 1;
type Schedule = tt_execution::runtime::Valve;
#[cfg(target_arch = "arm")]
type StackHeap<'a> = tt_memory::heap::Heap<'a, tt_memory::memory::Constant<8>>;
#[cfg(target_arch = "x86")]
const IRQ_MASK: Option<(bool, bool)> = Some((false, true));

#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../common/pc/mod.rs"]
mod pc_image;
