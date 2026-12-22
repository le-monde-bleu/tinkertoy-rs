#![forbid(unsafe_code)]
use crate::Link;
use tinkertoy_rs::interaction::{Error, ResultKind};
#[derive(Default)]
pub(crate) struct State {
    link: Link,
    frame: [u8; 8],
    used: usize,
    reply: u32,
    read: u8,
}
fn packet(code: u8, id: u16, value: u8) -> u32 {
    let [lo, hi] = id.to_le_bytes();
    u32::from_le_bytes([code, lo, hi, value])
}
impl State {
    pub(crate) fn byte(&mut self, b: u8) {
        if self.used == 0 && b != 0xa5 {
            return;
        }
        self.frame[self.used] = b;
        self.used += 1;
        if self.used < 8 {
            return;
        }
        self.used = 0;
        // One command outstanding. Bursts outside this protocol are not admitted.
        if self.reply != 0 || self.read != 0 {
            return;
        }
        let [_, op, client, lo, hi, value, sum, end] = self.frame;
        let id = u16::from_le_bytes([lo, hi]);
        if end != 0x5a || sum != (op ^ client ^ lo ^ hi ^ value) {
            self.reply = 8;
            return;
        }
        self.reply = match op {
            1 => match self.link.begin(client, id) {
                Ok(n) => packet(1, n, 0),
                Err(Error::Busy) => 2,
                Err(Error::Invalid) => 3,
                Err(Error::Exhausted) => 4,
            },
            2 => {
                if self.link.response(id, value) {
                    5
                } else {
                    6
                }
            }
            3 => {
                if self.link.cancel(client, id) {
                    5
                } else {
                    6
                }
            }
            4 => {
                if self.link.barrier(id) {
                    5
                } else {
                    6
                }
            }
            5 => {
                // 1 is an immediate poll. Larger values bound the SVC
                // consumer wait without assuming a tick between UART frames.
                self.read = value.max(1);
                0
            }
            _ => 8,
        }
    }
    pub(crate) fn fetch(&mut self) -> u32 {
        if self.read == 0 {
            return core::mem::take(&mut self.reply);
        }
        let Some(msg) = self.link.receive() else {
            if self.read > 1 {
                return 0;
            }
            self.read = 0;
            return 7;
        };
        self.read = 0;
        let (code, value) = match msg.result {
            ResultKind::Data(x) => (16, x),
            ResultKind::Cancelled => (18, 0),
            ResultKind::Timeout => (20, 0),
        };
        packet(code + msg.client, msg.id, value)
    }
}

impl State {
    pub(crate) fn advance(&mut self) {
        self.link.tick();
        if self.read > 1 {
            self.read -= 1
        }
    }
}
#[cfg(app_sampler)]
pub(crate) fn deliver(
    reply: u32,
    app: &mut application::App,
    pool: &mut crate::Storage,
) -> [u8; 4] {
    use tinkertoy_rs::app::Sampler;
    let [kind, lo, hi, value] = reply.to_le_bytes();
    let byte = if matches!(kind, 16 | 17) {
        app.sample(pool, kind - 16, u16::from_le_bytes([lo, hi]), value)
    } else {
        value
    };
    [kind, lo, hi, byte]
}
