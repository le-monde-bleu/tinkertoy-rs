#[cfg(dynamic)]
pub(super) fn masked<T>(f: impl FnOnce() -> T) -> T {
    let old: u32;
    // SAFETY: one CPU, no heap users in NMI/fault paths. Restore the
    // previous mask even when called inside an already masked ISR.
    unsafe { asm!("pushfd","pop {}","cli",out(reg) old) }
    let result = f();
    if old & 512 != 0 {
        unsafe { asm!("sti", options(nostack)) }
    }
    result
}
