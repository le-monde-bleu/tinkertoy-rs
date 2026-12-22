#![no_std]
#![forbid(unsafe_code)]

use tt_api::{Sensor, Threshold};
use tt_protocol::wire::{message, Watch, DRY, MOISTURE, WET};
pub fn input(kind: u16, value: u32) -> Option<u32> {
    (kind == MOISTURE).then_some(value)
}
pub fn sample(port: &mut impl Sensor, threshold: Threshold) {
    let watch = match threshold {
        Threshold::Dry => Watch::ForDry,
        Threshold::Wet => Watch::ForWet,
    };
    if watch.sample(port.moisture()).is_some() {
        port.post(threshold)
    }
}
pub fn notify(port: &mut impl Sensor, threshold: Threshold) {
    let (kind, next) = match threshold {
        Threshold::Dry => (DRY, Threshold::Wet),
        Threshold::Wet => (WET, Threshold::Dry),
    };
    if port.send(&message(kind, 0)) {
        port.replace_reader(next)
    }
}
