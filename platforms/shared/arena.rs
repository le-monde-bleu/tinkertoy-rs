//! Single-core Cortex-M and IA-32 allocator. No allocation in NMI or fault
//! handlers. Only maskable interrupts can enter the heap. Metadata is separate.
use core::{
    alloc::{GlobalAlloc, Layout},
    arch::asm,
    ptr::{addr_of_mut, null_mut},
};
use tinkertoy_rs::memory::{Aligner, Constant};
#[cfg(not(heap_buddy))]
use tinkertoy_rs::memory::{Book, FreeList};
#[cfg(heap_buddy)]
#[path = "buddy.rs"]
mod buddy;
#[cfg(heap_buddy)]
type Index = buddy::Index;
#[cfg(not(heap_buddy))]
type Index = FreeList<20>;
const CAP: usize = 1024;
#[repr(C, align(8))]
struct Arena {
    _storage: [u8; CAP],
}
static mut DATA: Arena = Arena { _storage: [0; CAP] };
struct State {
    book: Index,
    live: usize,
    peak: usize,
    calls: usize,
    frees: usize,
    failed: usize,
}
static mut STATE: State = State {
    book: Index::new(CAP),
    live: 0,
    peak: 0,
    calls: 0,
    frees: 0,
    failed: 0,
};
fn locked<T>(f: impl FnOnce(&mut State) -> T) -> T {
    let old: u32;
    // SAFETY: one CPU, no heap users in NMI/fault paths. Restore the
    // previous mask even when called inside an already masked ISR.
    #[cfg(target_arch = "x86")]
    unsafe {
        asm!("pushfd","pop {}","cli",out(reg) old)
    }
    #[cfg(target_arch = "arm")]
    unsafe {
        asm!("mrs {}, PRIMASK","cpsid i",out(reg) old,options(nostack))
    }
    // Only private non-allocating operations run under this mask.
    let result = f(unsafe { &mut *addr_of_mut!(STATE) });
    #[cfg(target_arch = "x86")]
    if old & 512 != 0 {
        unsafe { asm!("sti", options(nostack)) }
    }
    #[cfg(target_arch = "arm")]
    unsafe {
        asm!("msr PRIMASK, {}",in(reg) old,options(nostack))
    }
    result
}
fn base() -> *mut u8 {
    addr_of_mut!(DATA).cast()
}
#[no_mangle]
#[inline(never)]
extern "C" fn kmalloc(size: usize) -> *mut u8 {
    locked(|s| {
        let extent = Constant::<8>::size(size).and_then(|n| {
            #[cfg(heap_buddy)]
            {
                s.book.take(n)
            }
            #[cfg(not(heap_buddy))]
            {
                s.book.take(n).map(|b| (b.offset(), b.size()))
            }
        });
        if let Some((offset, len)) = extent {
            s.live += len;
            s.peak = s.peak.max(s.live);
            s.calls = s.calls.wrapping_add(1);
            base().wrapping_add(offset)
        } else {
            s.failed = s.failed.wrapping_add(1);
            null_mut()
        }
    })
}
/// Caller owns this live allocation. A freed address must not be reused.
#[no_mangle]
#[inline(never)]
unsafe extern "C" fn kfree(p: *mut u8) {
    if let Some(offset) = (p as usize).checked_sub(base() as usize) {
        release(offset)
    }
}
fn release(offset: usize) {
    locked(|s| {
        if let Some(n) = s.book.release_offset(offset) {
            s.live -= n;
            s.frees = s.frees.wrapping_add(1)
        }
    })
}
struct Kernel;
#[global_allocator]
static HEAP: Kernel = Kernel;
// SAFETY: unique, disjoint extents, 8-byte aligned base and lengths, no unwinding.
unsafe impl GlobalAlloc for Kernel {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        if l.align() > 8 {
            return null_mut();
        }
        kmalloc(l.size())
    }
    unsafe fn dealloc(&self, p: *mut u8, _: Layout) {
        // SAFETY: GlobalAlloc requires the original live allocation.
        unsafe { kfree(p) }
    }
}
#[cfg(target_arch = "x86")]
pub fn stats() -> [usize; 5] {
    locked(|s| [s.live, s.peak, s.calls, s.frees, s.failed])
}
#[cfg(target_arch = "arm")]
#[no_mangle]
static HEAP_RECORD: [[core::sync::atomic::AtomicUsize; 5]; 4] =
    [const { [const { core::sync::atomic::AtomicUsize::new(0) }; 5] }; 4];
#[cfg(target_arch = "arm")]
pub fn snapshot(index: usize) -> usize {
    locked(|s| {
        let values = [s.live, s.peak, s.calls, s.frees, s.failed];
        for (dst, value) in HEAP_RECORD[index].iter().zip(values) {
            dst.store(value, core::sync::atomic::Ordering::Relaxed);
        }
        s.live
    })
}
pub fn exercise() {
    // Test exhaustion and recovery before measuring queue allocations.
    let p = kmalloc(CAP);
    assert!(!p.is_null() && kmalloc(1).is_null());
    unsafe { kfree(p) }
    let again = kmalloc(CAP);
    assert_eq!(p, again);
    unsafe { kfree(again) }
    locked(|s| {
        assert!(s.live == 0 && s.failed == 1 && s.calls == s.frees);
        s.calls = 0;
        s.frees = 0;
        s.peak = 0;
        s.failed = 0;
    });
}
