//! Sampler accepts one pending measurement. Refusal has no side effects.
#![no_std]
#![forbid(unsafe_code)]

pub fn sample(raw: u16, mut emit: impl FnMut(u8)) {
    for b in raw.to_le_bytes() {
        emit(b)
    }
}
#[derive(Default)]
pub struct App {
    millivolts: Option<u16>,
}
impl App {
    pub fn accept(&mut self, bytes: &[u8; 2]) -> bool {
        let raw = u16::from_le_bytes(*bytes);
        if self.millivolts.is_some() || raw > 4095 {
            return false;
        }
        self.millivolts = Some((u32::from(raw) * 3300 / 4095) as u16);
        true
    }
    pub fn take(&mut self) -> Option<u16> {
        self.millivolts.take()
    }

    /// The consumer decides when it is ready. The delivery port retains
    /// the rejected request until this application retries it.
    pub fn retry(
        &mut self,
        mut deliver: impl FnMut(&mut Self) -> bool,
        mut log: impl FnMut(&[u8]),
    ) -> u16 {
        assert!(!deliver(self));
        let _first = self.take().unwrap();
        #[cfg(feature = "acceptance")]
        assert!(_first == 0);
        log(b"P15 FULL RETRY\n");
        assert!(deliver(self));
        let mv = self.take().unwrap();
        #[cfg(feature = "acceptance")]
        assert!(mv == 3300 && self.take().is_none());
        mv
    }
}
