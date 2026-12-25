// A closed experiment. Both compilations consume this one declaration.
pub const SAMPLE: u8 = 1;
pub const ALARM: u8 = 2;
pub const ACK: u8 = 3;
pub struct Link<const FROM: u8, const TO: u8>;
impl<const F: u8, const T: u8> Link<F, T> {
    pub const fn description(&self, target: u8) -> [u8; 3] {
        [F, T, target]
    }
}
pub const DATA: Link<SAMPLE, ALARM> = Link;
pub const CONFIRM: Link<ALARM, ACK> = Link;
pub const fn describe(target: u8) -> [[u8; 3]; 2] {
    [
        DATA.description(target),
        if cfg!(feature = "direct") {
            [0, 0, target]
        } else {
            CONFIRM.description(target)
        },
    ]
}
