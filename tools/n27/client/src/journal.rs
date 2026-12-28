//! Owns the consumer side. Only the external writer holds a live lease.
use tinkertoy_rs::transfer::{Channel, Notice, Stopped, Tagged};
use writer::Writer;

pub struct Journal<'a> {
    port: Channel<'a, Tagged>,
    writer: Option<Writer<'a>>,
    stopped: Option<Stopped<'a, 1>>,
    key: u16,
    notified: bool,
}
impl<'a> Journal<'a> {
    pub fn new(buf: &'a mut [u8; 1]) -> Self {
        Self {
            port: Channel::new(buf).unwrap(),
            writer: None,
            stopped: None,
            key: 0,
            notified: false,
        }
    }
    pub(super) fn reserve(&mut self, key: u16, value: u8) -> Option<()> {
        if self.key != 0 {
            return None;
        }
        let lease = self.port.submit().ok()?;
        self.writer = Some(Writer::new(lease, value));
        self.key = key;
        self.notified = false;
        Some(())
    }
    pub(super) fn step(&mut self, op: u8, id: u16) -> Option<u8> {
        if id == 0 || id != self.key {
            return None;
        }
        match op {
            7 => self.writer.as_mut()?.write()?,
            8 => match self.writer.take()?.stop() {
                Ok(token) => self.stopped = Some(token),
                Err(writer) => {
                    self.writer = Some(writer);
                    return None;
                }
            },
            9 if !self.notified && self.port.advance_device() == Notice::Queued => {
                self.notified = true
            }
            10 => self.port.give_back(self.stopped.take()?).unwrap(),
            11 => {
                let [v] = self.port.poll()?;
                self.key = 0;
                return Some(v);
            }
            _ => return None,
        }
        Some(0)
    }
}
