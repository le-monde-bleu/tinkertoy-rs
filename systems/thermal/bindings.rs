use super::{call, finish_event, send_packet};
use tt_services::wire::{decode, message};

pub(super) fn incoming(bytes: [u8; 8], level: &mut u32) -> Option<u8> {
    let (kind, value) = decode(bytes)?;
    *level = tt_temperature::sample(kind, value)?;
    Some(1)
}

extern "C" fn evaluate() {
    call(1, 2, 0); // Queue telemetry first.
    if tt_temperature::overheated(call(3, 0, 0)) {
        call(1, 3, 0); // Urgent alarm must leave before telemetry.
    }
    finish_event()
}

extern "C" fn telemetry() {
    send_packet(&message(41, call(3, 0, 0)));
    finish_event()
}

extern "C" fn alarm() {
    send_packet(&message(42, call(3, 0, 0)));
    finish_event()
}

pub(super) fn entries(idle: usize) -> [usize; 4] {
    [idle, evaluate as usize, telemetry as usize, alarm as usize]
}
