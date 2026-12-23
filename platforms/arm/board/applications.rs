#![forbid(unsafe_code)]
use super::*;
#[cfg(not(any(app_thermal, route_interaction)))]
#[allow(dead_code)]
#[path = "../../shared/callbacks.rs"]
mod callbacks;
#[cfg(app_thermal)]
#[path = "../../shared/thermal.rs"]
pub(super) mod thermal;
pub(super) fn call(id: u32, a: usize, b: usize) -> u32 {
    service(id, [a, b, 0])
}
pub(crate) fn emit(bytes: &[u8]) -> bool {
    call(4, bytes.as_ptr() as usize, bytes.len()) == bytes.len() as u32
}
pub(super) extern "C" fn exit() -> ! {
    call(2, 0, 0);
    machine::halt()
}

#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn reader() {
    callbacks::read(Watch::ForDry)
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn reader_wet() {
    callbacks::read(Watch::ForWet)
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn dry() {
    callbacks::notify(Watch::ForDry)
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn wet() {
    callbacks::notify(Watch::ForWet)
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn open() {
    #[cfg(route_test)]
    machine::require(call(12, 1, 0) == u32::MAX);
    callbacks::open()
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn close() {
    callbacks::close()
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn alert() {
    callbacks::alert()
}
#[cfg(not(any(app_thermal, route_interaction)))]
pub(super) extern "C" fn translator() -> ! {
    let mut input = [0u8; 32];
    let mut output = [0u8; 64];
    loop {
        if call(3, input.as_mut_ptr() as usize, 32) == 32 {
            let size = callbacks::translate_frame(&input, &mut output);
            if let Some(n) = size {
                emit(&output[..n]);
            }
        }
    }
}
