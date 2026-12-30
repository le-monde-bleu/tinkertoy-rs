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
    let mut control = |mv, _expected: u8, _key: u32| {
        let (id, v) = stage(degrees(mv).unwrap());
        #[cfg(feature = "acceptance")]
        assert!(id == _key && v == _expected);
        let (high, receipt) = report(id, v);
        #[cfg(feature = "acceptance")]
        if high {
            assert!(!fan.apply(id, true, None))
        }
        assert!(fan.apply(id, high, receipt) && fan.on() == high);
        #[cfg(feature = "acceptance")]
        assert!(!fan.apply(id, high, receipt));
        high
    };
    let first = control(initial_mv, 2, 1);
    log(if first {
        b"EDGE 1 ON\n"
    } else {
        b"EDGE 1 OFF\n"
    });
    let cooling = control(next(None), 125, 2);
    log(if cooling {
        b"EDGE 2 ON\n"
    } else {
        b"EDGE 2 OFF\n"
    });
    let feedback = if cooling { 0 } else { 4095 };
    let last = control(next(Some(feedback)), 2, 3);
    log(if last {
        b"EDGE 3 ON\n"
    } else {
        b"EDGE 3 OFF\n"
    });
}
