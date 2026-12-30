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

/// The pending sample is retried before submitting feedback to the probe.
pub fn run(
    initial_mv: u16,
    mut next: impl FnMut(Option<u16>) -> u16,
    mut stage: impl FnMut(u8) -> (u32, u8),
    mut report: impl FnMut(u32, u8) -> (bool, Option<u32>),
    mut log: impl FnMut(&[u8]),
) {
    let mut fan = Fan::default();
    let mut control = |mv, expected, key| {
        let (id, v) = stage(degrees(mv).unwrap());
        assert!(id == key);
        assert!(v == expected);
        let (high, receipt) = report(id, v);
        if high {
            assert!(!fan.apply(id, true, None))
        }
        assert!(fan.apply(id, high, receipt) && fan.on() == high);
        assert!(!fan.apply(id, high, receipt));
        high
    };
    assert!(!control(initial_mv, 2, 1));
    log(b"EDGE 1 OFF\n");
    let cooling = control(next(None), 125, 2);
    assert!(cooling);
    log(b"EDGE 2 ON\n");
    let feedback = if cooling { 0 } else { 4095 };
    assert!(!control(next(Some(feedback)), 2, 3));
}
