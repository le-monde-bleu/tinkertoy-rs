#![cfg_attr(target_os = "none", no_std)]
#![cfg_attr(target_os = "none", no_main)]
#[cfg(not(target_os = "none"))]
fn main() {
    eprintln!("Build for thumbv7m-none-eabi. See README.md");
}
#[cfg(target_os = "none")]
#[path = "../../apps/reference/monitor.rs"]
mod monitor;
#[cfg(target_os = "none")]
mod board {
    use super::monitor::*;
    #[panic_handler]
    fn panic(_: &core::panic::PanicInfo) -> ! {
        finish(0)
    }
    fn finish(trace: u32) -> ! {
        // The instruction emulator stops here and reads the trace in r0.
        unsafe { core::arch::asm!("bkpt #0","2: b 2b",in("r0") trace, options(noreturn)) }
    }
    #[no_mangle]
    pub extern "C" fn reset() -> ! {
        let mut trace = 0u32;
        let result = demo(&mut Monitor::new(), |e| {
            trace = (trace << 4)
                | match e {
                    Event::Timer(_) => 1,
                    Event::Dry => 2,
                    Event::Wet => 3,
                    Event::ReaderDone => 4,
                };
        });
        finish(if result.is_ok() { trace } else { 0 })
    }
}
