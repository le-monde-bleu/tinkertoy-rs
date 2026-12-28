//! Only one of the two capability types can be live in a lane.
use tinkertoy_rs::transfer::{Channel, Notice, Stopped, Tagged};
use writer::Writer;

enum Lease<'a> {
    Active(Writer<'a>),
    Halted(Stopped<'a, 1>),
}

pub struct Journal<'a> {
    port: Channel<'a, Tagged>,
    lease: Option<Lease<'a>>,
    key: u16,
    notified: bool,
}
impl<'a> Journal<'a> {
    pub fn new(buf: &'a mut [u8; 1]) -> Self {
        Self {
            port: Channel::new(buf).unwrap(),
            lease: None,
            key: 0,
            notified: false,
        }
    }
    pub(super) fn reserve(&mut self, key: u16, value: u8) -> Option<()> {
        if self.key != 0 {
            return None;
        }
        self.lease = Some(Lease::Active(Writer::new(self.port.submit().ok()?, value)));
        self.key = key;
        self.notified = false;
        Some(())
    }
    pub(super) fn step(&mut self, op: u8, id: u16) -> Option<u8> {
        if id == 0 || id != self.key {
            return None;
        }
        match op {
            7 => match self.lease.as_mut()? {
                Lease::Active(w) => w.write()?,
                _ => return None,
            },
            8 | 10 => match (op, self.lease.take()?) {
                (8, Lease::Active(w)) => match w.stop() {
                    Ok(token) => self.lease = Some(Lease::Halted(token)),
                    Err(w) => {
                        self.lease = Some(Lease::Active(w));
                        return None;
                    }
                },
                (10, Lease::Halted(token)) => assert!(self.port.give_back(token).is_ok()),
                (_, lease) => {
                    self.lease = Some(lease);
                    return None;
                }
            },
            9 if !self.notified && self.port.advance_device() == Notice::Queued => {
                self.notified = true
            }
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
