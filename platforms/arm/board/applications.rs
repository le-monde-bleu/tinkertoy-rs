#![forbid(unsafe_code)]
use super::*;
#[allow(dead_code)]
#[path = "../../shared/callbacks.rs"]
mod callbacks;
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

pub(super) extern "C" fn reader() {
    callbacks::read(Watch::ForDry)
}
pub(super) extern "C" fn reader_wet() {
    callbacks::read(Watch::ForWet)
}
pub(super) extern "C" fn dry() {
    callbacks::notify(Watch::ForDry)
}
pub(super) extern "C" fn wet() {
    callbacks::notify(Watch::ForWet)
}
pub(super) extern "C" fn open() {
    #[cfg(route_test)]
    machine::require(call(12, 1, 0) == u32::MAX);
    callbacks::open()
}
pub(super) extern "C" fn close() {
    callbacks::close()
}
pub(super) extern "C" fn alert() {
    callbacks::alert()
}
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
