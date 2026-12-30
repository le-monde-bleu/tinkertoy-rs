#![no_std]
#![forbid(unsafe_code)]
/// A 0..3300 mV linear probe. Calibration is a separate stage.
pub fn degrees(mv: u16) -> Option<u8> {
    (mv <= 3300).then(|| (u32::from(mv) * 125 / 3300) as u8)
}
#[derive(Default)]
pub struct Fan {
    on: bool,
    last: u32,
}
impl Fan {
    pub fn apply(&mut self, key: u32, hot: bool, alarm: Option<u32>) -> bool {
        if self.last.checked_add(1) != Some(key) || alarm != hot.then_some(key) {
            return false;
        }
        self.last = key;
        self.on = hot;
        true
    }
    pub fn on(&self) -> bool {
        self.on
    }
}
