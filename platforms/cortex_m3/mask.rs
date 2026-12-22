#[cfg(feature = "alloc")]
pub(super) fn masked<T>(f: impl FnOnce() -> T) -> T {
    let old: u32;
    // SAFETY: one CPU, no heap users in NMI/fault paths. Restore the
    // previous mask even when called inside an already masked ISR.
    unsafe { asm!("mrs {}, PRIMASK","cpsid i",out(reg) old,options(nostack)) }
    let result = f();
    unsafe { asm!("msr PRIMASK, {}",in(reg) old,options(nostack)) }
    result
}
