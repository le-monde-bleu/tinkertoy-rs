//! Deterministic host adapter. Models pending input separately from IRQ masking.
use super::io::Serial;
use std::collections::VecDeque;
#[derive(Default)]
pub struct Port {
    input: VecDeque<u8>,
    pub output: Vec<u8>,
    enabled: bool,
}
impl Port {
    pub fn inject(&mut self, bytes: &[u8]) {
        self.input.extend(bytes);
    }
    pub fn pending(&self) -> bool {
        self.enabled && !self.input.is_empty()
    }
}
impl Serial for Port {
    fn read(&mut self) -> Option<u8> {
        self.input.pop_front()
    }
    fn write(&mut self, bytes: &[u8]) {
        self.output.extend_from_slice(bytes)
    }
    fn rx_irq(&mut self, enabled: bool) {
        self.enabled = enabled
    }
}
