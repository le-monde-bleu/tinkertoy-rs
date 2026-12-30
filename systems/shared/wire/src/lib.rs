//! Wire formats used by the reference EmulationController (little endian ARM).
#![no_std]
#![forbid(unsafe_code)]

pub const MAGIC: u16 = 0x4657;
pub const MOISTURE: u16 = 3;
pub const WATER: u16 = 4;
pub const DRY: u16 = 5;
pub const WET: u16 = 6;
pub const ACK: u16 = 7;
pub const EMPTY: u16 = 8;
pub fn message(kind: u16, value: u32) -> [u8; 8] {
    let [a, b] = MAGIC.to_le_bytes();
    let [c, d] = kind.to_le_bytes();
    let [e, f, g, h] = value.to_le_bytes();
    [a, b, c, d, e, f, g, h]
}
pub fn decode([a, b, c, d, e, f, g, h]: [u8; 8]) -> Option<(u16, u32)> {
    (u16::from_le_bytes([a, b]) == MAGIC)
        .then_some((u16::from_le_bytes([c, d]), u32::from_le_bytes([e, f, g, h])))
}

#[derive(Default)]
pub struct Input(tt_modules::services::FrameReceiver<8>);
impl Input {
    pub fn next(&mut self, read: impl FnMut() -> Option<u8>) -> Option<(u16, u32)> {
        self.0.receive(read, |frame| decode(*frame))
    }
}
