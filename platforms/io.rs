//! Single-core serial device contract. No register addresses in clients.
pub trait Serial {
    fn read(&mut self) -> Option<u8>;
    fn write(&mut self, bytes: &[u8]);
    fn rx_irq(&mut self, enabled: bool);
}
