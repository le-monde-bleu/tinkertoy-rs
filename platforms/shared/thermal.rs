//! One sample per exchange. The wire and service numbers stay in the image.
#![forbid(unsafe_code)]
use super::{call, emit};
use tinkertoy_rs::wire::message;

pub(crate) fn entries(idle: usize) -> [usize; 4] {
    [idle, evaluate as usize, telemetry as usize, alarm as usize]
}

fn finish() {
    // On ARM the return trampoline invokes service 2.
    #[cfg(target_arch = "x86")]
    super::complete()
}

extern "C" fn evaluate() {
    call(1, 2, 0);
    if application::overheated(call(3, 0, 0)) {
        call(1, 3, 0);
    }
    finish()
}

extern "C" fn telemetry() {
    emit(&message(41, call(3, 0, 0)));
    finish()
}

extern "C" fn alarm() {
    emit(&message(42, call(3, 0, 0)));
    finish()
}
