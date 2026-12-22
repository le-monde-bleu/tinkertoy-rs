#![no_std]
#![forbid(unsafe_code)]

use tt_api::Valve;
use tt_protocol::wire::{message, ACK, DRY, EMPTY, WATER, WET};
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Input {
    Level(u32),
    Open,
    Close,
}
pub fn input(kind: u16, value: u32) -> Option<Input> {
    match kind {
        WATER => Some(Input::Level(value)),
        DRY => Some(Input::Open),
        WET => Some(Input::Close),
        _ => None,
    }
}
pub fn open(port: &mut impl Valve) {
    if port.water() == 0 {
        port.alert()
    } else {
        port.set_open(true);
    }
}
pub fn close(port: &mut impl Valve) {
    if port.set_open(false) {
        port.send(&message(ACK, 0));
    }
}
pub fn alert(port: &mut impl Valve) {
    port.send(&message(EMPTY, 0));
}
