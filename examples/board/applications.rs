#![forbid(unsafe_code)]
use super::*;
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
    if Watch::ForDry.sample(call(3, 0, 0)).is_some() {
        call(1, 2, 0);
    }
}
pub(super) extern "C" fn reader_wet() {
    if Watch::ForWet.sample(call(3, 0, 0)).is_some() {
        call(1, 3, 0);
    }
}
pub(super) extern "C" fn dry() {
    if emit(&message(DRY, 0)) {
        call(0, 1, reader_wet as usize);
    }
}
pub(super) extern "C" fn wet() {
    if emit(&message(WET, 0)) {
        call(0, 1, reader as usize);
    }
}
pub(super) extern "C" fn open() {
    #[cfg(route_test)]
    machine::require(call(12, 1, 0) == u32::MAX);
    if call(3, 0, 0) == 0 {
        call(1, 2, 0);
    } else {
        call(6, 0, 0);
    }
}
pub(super) extern "C" fn close() {
    if call(7, 0, 0) != 0 {
        emit(&message(ACK, 0));
    }
}
pub(super) extern "C" fn alert() {
    emit(&message(EMPTY, 0));
}
pub(super) extern "C" fn translator() -> ! {
    let mut input = [0u8; 32];
    let mut output = [0u8; 64];
    loop {
        if call(3, input.as_mut_ptr() as usize, 32) == 32 {
            if let Some(n) = translate(&input, &mut output) {
                emit(&output[..n]);
            }
        }
    }
}
